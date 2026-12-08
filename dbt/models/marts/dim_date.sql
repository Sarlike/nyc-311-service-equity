with bounds as (
    select min(created_at)::date as d0, max(created_at)::date as d1
    from {{ ref('stg_311_requests') }}
    where not dq_future_created
)

select
    cast(strftime(d, '%Y%m%d') as integer)    as date_key,
    d::date                                   as date,
    year(d)                                   as year,
    quarter(d)                                as quarter,
    month(d)                                  as month,
    strftime(d, '%b')                         as month_name,
    date_trunc('month', d)::date              as month_start,
    date_trunc('week', d)::date               as week_start,
    isodow(d)                                 as iso_day_of_week,
    strftime(d, '%a')                         as day_name,
    isodow(d) in (6, 7)                       as is_weekend
from bounds, range(bounds.d0, bounds.d1 + interval 1 day, interval 1 day) t(d)
