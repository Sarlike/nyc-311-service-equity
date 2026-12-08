select
    f.agency,
    coalesce(s.agency_name, f.agency)        as agency_name,
    count(*)                                 as total_requests
from {{ ref('fct_service_requests') }} f
left join {{ ref('agencies') }} s using (agency)
where f.agency is not null
group by all
