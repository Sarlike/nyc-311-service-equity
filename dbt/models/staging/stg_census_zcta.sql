-- ACS 5-year demographics per ZIP code tabulation area (ZCTA).
-- ZCTAs and USPS ZIPs are not identical, but they line up for almost all
-- residential NYC ZIPs, which is the standard approximation.

select
    zcta                                                              as zip,
    population,
    median_household_income,
    population_below_poverty / nullif(poverty_universe, 0)            as poverty_rate,
    renter_occupied_units / nullif(occupied_housing_units, 0)         as renter_share
from read_parquet('{{ var("data_dir") }}/raw/census/acs_zcta.parquet')
where population > 0
