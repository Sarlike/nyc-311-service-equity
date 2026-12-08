-- Resolution curves by cohort (the month a ticket was opened), like retention
-- curves: what share of a month's tickets were closed within N days?
--
-- Right-censoring: a cohort only gets a value for day N once every ticket in
-- it has had N full days to close. Recent cohorts therefore have shorter curves
-- instead of falsely low numbers.

with tickets as (
    select
        date_trunc('month', created_at)::date                          as cohort_month,
        coalesce(borough, 'UNKNOWN')                                   as borough,
        (select max(created_at) from {{ ref('fct_service_requests') }}) as as_of_ts,
        case when closed_at is not null
             then date_diff('second', created_at, closed_at) / 86400.0 end as days_to_close
    from {{ ref('fct_service_requests') }}
    where not dq_instant_close
),

checkpoints as (
    select unnest([1, 3, 7, 14, 30, 60, 90]) as day_n
),

curves as (
    select
        t.cohort_month,
        grouping(t.borough) = 1                                         as is_total,
        t.borough,
        c.day_n,
        count(*)                                                        as cohort_size,
        avg(case when t.days_to_close <= c.day_n then 1 else 0 end)     as pct_closed,
        max(t.as_of_ts)                                                 as as_of_ts
    from tickets t
    cross join checkpoints c
    group by grouping sets ((t.cohort_month, t.borough, c.day_n), (t.cohort_month, c.day_n))
)

select
    cohort_month,
    case when is_total then 'CITYWIDE' else borough end                as borough,
    day_n,
    cohort_size,
    case
        when cohort_month + interval 1 month + to_days(day_n) <= as_of_ts
            then pct_closed
    end                                                                 as pct_closed
from curves
