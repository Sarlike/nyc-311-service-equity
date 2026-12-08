-- "Same problem, different wait": median resolution time for each of the
-- 25 highest-volume complaint types, by borough, against the citywide median.

with top_types as (
    select complaint_type
    from {{ ref('dim_complaint_type') }}
    where city_median_hours is not null
    order by total_requests desc
    limit 25
)

select
    f.complaint_type,
    d.complaint_category,
    d.primary_agency,
    f.borough,
    count(*)                                                       as requests,
    count(*) filter (where f.is_kpi_eligible)                      as kpi_eligible_requests,
    median(f.resolution_hours) filter (where f.is_kpi_eligible)    as median_resolution_hours,
    d.city_median_hours,
    exp(avg(f.log_ratio_vs_city))                                  as wait_index,
    avg(f.is_on_time::int)                                       as on_time_rate
from {{ ref('fct_service_requests') }} f
join top_types using (complaint_type)
join {{ ref('dim_complaint_type') }} d using (complaint_type)
where f.borough is not null
group by all
having count(*) filter (where f.is_kpi_eligible) >= 100
