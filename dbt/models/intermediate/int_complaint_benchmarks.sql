-- Citywide benchmark resolution time for each complaint type.
--
-- This is the core of the equity method. Comparing raw response times between
-- neighborhoods is misleading, because neighborhoods file different kinds of
-- complaints: a noise call closes in hours, a housing repair takes weeks. So
-- every ticket is compared with the citywide median for the *same* complaint
-- type, and those ratios are averaged per neighborhood later.

select
    complaint_type,
    count(*)                                         as kpi_eligible_requests,
    median(resolution_hours)                         as city_median_hours,
    -- On-time target: 3 in 4 tickets of this type close within this time citywide.
    quantile_cont(resolution_hours, 0.75)            as on_time_target_hours,
    quantile_cont(resolution_hours, 0.9)             as city_p90_hours
from {{ ref('stg_311_requests') }}
where resolution_hours is not null
  and not dq_instant_close
group by 1
having count(*) >= 200   -- too few closures gives an unstable benchmark
