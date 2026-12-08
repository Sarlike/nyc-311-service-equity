-- Fact table: one row per service request.

with requests as (
    select * from {{ ref('stg_311_requests') }}
    where not dq_missing_id and not dq_missing_created and not dq_future_created
),

as_of as (
    select max(created_at) as as_of_ts from requests
)

select
    r.request_id,
    cast(strftime(r.created_at, '%Y%m%d') as integer)                  as date_key,
    r.created_at,
    r.closed_at,
    r.due_at,
    r.agency,
    r.complaint_type,
    r.descriptor,
    r.status,
    r.zip,
    r.borough,
    r.community_board,
    r.channel,
    r.latitude,
    r.longitude,

    r.resolution_hours,
    r.closed_at is not null                                            as is_closed,

    -- Resolution-time KPIs use real closures only (no auto-closures).
    r.resolution_hours is not null and not r.dq_instant_close          as is_kpi_eligible,

    -- On-time = closed within the citywide 75th-percentile time for the same
    -- complaint type. Agencies set their own due date on under 1% of tickets,
    -- so that field cannot serve as an SLA (see dq_summary).
    b.on_time_target_hours,
    case
        when b.on_time_target_hours is null or r.dq_instant_close then null
        when r.resolution_hours is not null then r.resolution_hours <= b.on_time_target_hours
        when r.closed_at is null
             and date_diff('second', r.created_at, a.as_of_ts) / 3600.0 > b.on_time_target_hours
            then false                               -- still open and already late
    end                                                                as is_on_time,

    -- The agency's own due date, where one exists.
    case
        when r.due_at is null or r.due_at < r.created_at then null
        when r.closed_at is not null then r.closed_at <= r.due_at
        when a.as_of_ts > r.due_at then false      -- still open and already overdue
    end                                                                as met_due_date,

    r.closed_at is null
        and date_diff('day', r.created_at, a.as_of_ts) > {{ var('backlog_days') }}
                                                                       as is_backlog,

    -- ln(this ticket's hours / citywide median for its complaint type).
    -- 0 = typical, +0.69 = twice as slow, -0.69 = twice as fast.
    case
        when r.resolution_hours is not null and not r.dq_instant_close
             and b.city_median_hours > 0
            then ln(greatest(r.resolution_hours, 0.1) / b.city_median_hours)
    end                                                                as log_ratio_vs_city,

    r.dq_instant_close,
    r.dq_invalid_zip,
    r.dq_missing_borough
from requests r
cross join as_of a
left join {{ ref('int_complaint_benchmarks') }} b using (complaint_type)
