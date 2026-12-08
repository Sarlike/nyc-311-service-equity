-- One row per complaint type, with the agency that handles most of them
-- and a broad category for charts. Rules are checked top to bottom.

with types as (
    select
        complaint_type,
        lower(complaint_type)  as ct,
        mode(agency)           as primary_agency,
        count(*)               as total_requests
    from {{ ref('fct_service_requests') }}
    where complaint_type is not null
    group by 1, 2
)

select
    t.complaint_type,
    t.primary_agency,
    case
        when t.ct like '%noise%'                                                         then 'Noise'
        when regexp_matches(t.ct, 'heat|plumbing|paint|door/window|water leak|unsanitary|electric|general construction|appliance|flooring|mold|elevator|safety')
             and t.primary_agency = 'HPD'                                                then 'Housing conditions'
        when regexp_matches(t.ct, 'parking|blocked driveway|vehicle|taxi|for hire')      then 'Parking & vehicles'
        when regexp_matches(t.ct, 'street|sidewalk|traffic|pothole|highway|curb|bike')   then 'Streets & traffic'
        when regexp_matches(t.ct, 'sanitation|dirty|litter|missed collection|graffiti|rodent|dumping|waste|recycl') then 'Sanitation & cleanliness'
        when regexp_matches(t.ct, 'water|sewer|hydrant')                                 then 'Water & sewer'
        when regexp_matches(t.ct, 'tree|park')                                           then 'Parks & trees'
        when regexp_matches(t.ct, 'homeless|encampment')                                 then 'Homelessness'
        when t.primary_agency = 'HPD'                                                    then 'Housing conditions'
        when t.primary_agency = 'DOB'                                                    then 'Buildings & construction'
        when t.primary_agency = 'NYPD'                                                   then 'Public safety & quality of life'
        else 'Other'
    end                                                                                  as complaint_category,
    t.total_requests,
    b.city_median_hours,
    b.city_p90_hours
from types t
left join {{ ref('int_complaint_benchmarks') }} b using (complaint_type)
