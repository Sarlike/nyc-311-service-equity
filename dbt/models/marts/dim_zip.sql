-- One row per NYC ZIP that appears in the data.
-- modzcta is NYC's "modified ZCTA": tiny ZIPs (single buildings, PO boxes)
-- merged into their neighbours. It is the geography used for equity analysis
-- and the map. Census fields are null when the Census extract was skipped.

with zips as (
    select zip, mode(borough) as borough
    from {{ ref('fct_service_requests') }}
    where zip is not null
    group by zip
)

select
    z.zip,
    z.borough,
    m.modzcta,
    m.modzcta_population,
    c.population            as census_population,
    c.median_household_income,
    c.poverty_rate,
    c.renter_share
from zips z
left join {{ ref('zip_to_modzcta') }} m on z.zip = lpad(m.zip::varchar, 5, '0')
left join {{ ref('stg_census_zcta') }} c on c.zip = m.modzcta::varchar
