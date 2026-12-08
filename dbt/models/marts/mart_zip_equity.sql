-- Neighborhood equity scorecard, one row per modified ZCTA (ZIP area).
--
-- wait_index: how long this area waits compared with the citywide median for
-- the *same* complaint types (geometric mean of per-ticket ratios).
--   1.00 = typical, 1.50 = 50% longer, 0.80 = 20% faster.
-- Only areas with enough closed tickets for a stable estimate are kept.

with per_area as (
    select
        z.modzcta,
        mode(f.borough)                                                     as borough,
        count(*)                                                            as requests,
        count(*) filter (where f.is_kpi_eligible)                           as kpi_eligible_requests,
        median(f.resolution_hours) filter (where f.is_kpi_eligible)         as median_resolution_hours,
        exp(avg(f.log_ratio_vs_city))                                       as wait_index,
        -- standard error of the mean log ratio, for a 95% confidence interval
        stddev_samp(f.log_ratio_vs_city) / sqrt(count(f.log_ratio_vs_city)) as log_ratio_se,
        avg(f.is_on_time::int)                                            as on_time_rate,
        avg(f.is_closed::int)                                               as closed_rate,
        sum(f.is_backlog::int)                                              as backlog_requests,
        avg(f.dq_instant_close::int)                                        as instant_close_rate,
        mode(f.complaint_type)                                              as top_complaint_type,
        max(z.modzcta_population)                                           as population,
        max(z.median_household_income)                                      as median_household_income,
        max(z.poverty_rate)                                                 as poverty_rate,
        max(z.renter_share)                                                 as renter_share
    from {{ ref('fct_service_requests') }} f
    join {{ ref('dim_zip') }} z using (zip)
    where z.modzcta is not null
    group by z.modzcta
)

select
    lpad(a.modzcta::varchar, 5, '0')                                as modzcta,
    -- NYC Health UHF neighborhood that contains this ZIP area
    coalesce(n.neighborhood, a.borough)              as neighborhood,
    borough,
    requests,
    kpi_eligible_requests,
    median_resolution_hours,
    wait_index,
    exp(ln(wait_index) - 1.96 * log_ratio_se)                        as wait_index_ci_low,
    exp(ln(wait_index) + 1.96 * log_ratio_se)                        as wait_index_ci_high,
    on_time_rate,
    closed_rate,
    backlog_requests,
    instant_close_rate,
    top_complaint_type,
    population,
    median_household_income,
    poverty_rate,
    renter_share,
    1000.0 * requests / nullif(population, 0)                        as requests_per_1k_residents
from per_area a
left join {{ ref('zip_neighborhoods') }} n
    on n.zip = lpad(a.modzcta::varchar, 5, '0')
where kpi_eligible_requests >= 300
