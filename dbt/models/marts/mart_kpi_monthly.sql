-- Headline KPIs by month and borough, plus a citywide row (borough = 'CITYWIDE').

with base as (
    select
        date_trunc('month', created_at)::date as month,
        coalesce(borough, 'UNKNOWN')          as borough,
        *
    from {{ ref('fct_service_requests') }}
),

grouped as (
    select
        month,
        grouping(borough) = 1                                       as is_total,
        borough,
        count(*)                                                    as requests,
        avg(is_closed::int)                                         as closed_rate,
        median(resolution_hours) filter (where is_kpi_eligible)     as median_resolution_hours,
        quantile_cont(resolution_hours, 0.9) filter (where is_kpi_eligible)
                                                                    as p90_resolution_hours,
        avg(is_on_time::int)                                      as on_time_rate,
        avg(dq_instant_close::int)                                  as instant_close_rate,
        sum(is_backlog::int)                                        as backlog_requests,
        exp(avg(log_ratio_vs_city))                                 as mix_adjusted_speed_index
    from base
    group by grouping sets ((month, borough), (month))
)

select
    month,
    case when is_total then 'CITYWIDE' else borough end as borough,
    requests,
    closed_rate,
    median_resolution_hours,
    p90_resolution_hours,
    on_time_rate,
    instant_close_rate,
    backlog_requests,
    mix_adjusted_speed_index
from grouped
