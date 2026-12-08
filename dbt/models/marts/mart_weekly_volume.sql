-- Weekly request volume by complaint category: input to the demand forecast.
-- Only complete weeks (Monday to Sunday) are included.

with weekly as (
    select
        date_trunc('week', f.created_at)::date as week_start,
        d.complaint_category,
        count(*)                               as requests
    from {{ ref('fct_service_requests') }} f
    join {{ ref('dim_complaint_type') }} d using (complaint_type)
    group by all
),

bounds as (
    select
        min(date_trunc('week', created_at))::date                          as first_week,
        (date_trunc('week', max(created_at)) - interval 7 day)::date        as last_full_week,
        min(created_at)                                                     as first_ts
    from {{ ref('fct_service_requests') }}
)

select w.*
from weekly w, bounds b
where w.week_start <= b.last_full_week
  and (w.week_start > b.first_week or b.first_ts::date = b.first_week)
