-- Wait index by geography and complaint category, so the dashboard can answer
-- "who waits longer for *noise* complaints?" as well as "for everything?".
--
-- geo_level: 'area' (modified ZCTA) or 'borough'
-- complaint_category: a category, or 'All complaints'

with base as (
    select
        z.modzcta,
        f.borough,
        d.complaint_category,
        f.log_ratio_vs_city,
        f.is_on_time,
        f.is_kpi_eligible,
        f.resolution_hours
    from {{ ref('fct_service_requests') }} f
    join {{ ref('dim_complaint_type') }} d using (complaint_type)
    left join {{ ref('dim_zip') }} z using (zip)
),

{% for level, col in [('area', 'modzcta'), ('borough', 'borough')] %}
{{ level }}_stats as (
    select
        '{{ level }}'                                                      as geo_level,
        {{ col }}::varchar                                                 as geo_id,
        coalesce(complaint_category, 'All complaints')                     as complaint_category,
        count(*)                                                           as requests,
        count(log_ratio_vs_city)                                           as closed_requests,
        exp(avg(log_ratio_vs_city))                                        as wait_index,
        stddev_samp(log_ratio_vs_city) / sqrt(count(log_ratio_vs_city))    as log_ratio_se,
        avg(is_on_time::int)                                               as on_time_rate,
        median(resolution_hours) filter (where is_kpi_eligible)            as median_resolution_hours
    from base
    where {{ col }} is not null
    group by grouping sets (({{ col }}, complaint_category), ({{ col }}))
){% if not loop.last %},{% endif %}
{% endfor %}

select
    geo_level,
    geo_id,
    complaint_category,
    requests,
    closed_requests,
    wait_index,
    exp(ln(wait_index) - 1.96 * log_ratio_se) as wait_index_ci_low,
    exp(ln(wait_index) + 1.96 * log_ratio_se) as wait_index_ci_high,
    on_time_rate,
    median_resolution_hours
from (select * from area_stats union all select * from borough_stats)
-- Too few closed tickets gives an unstable index; hide rather than mislead.
where closed_requests >= 100
