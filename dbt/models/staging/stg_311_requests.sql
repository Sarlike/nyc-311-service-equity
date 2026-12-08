-- One row per 311 service request: typed, cleaned, with data-quality flags.
-- Nothing is dropped here. Bad values are nulled and flagged so the quality
-- report can count them and the marts can decide what to exclude.

with raw as (
    select *
    from read_parquet('{{ var("data_dir") }}/raw/311/*.parquet', union_by_name = true)
),

deduped as (
    -- The API pages by offset, so a ticket that changes mid-download can
    -- appear twice. Keep the latest extracted copy.
    select *
    from raw
    qualify row_number() over (partition by unique_key order by _extracted_at desc) = 1
),

typed as (
    select
        try_cast(unique_key as bigint)                                as request_id,
        try_cast(nullif(created_date, '') as timestamp)               as created_at,
        try_cast(nullif(closed_date, '') as timestamp)                as closed_at_raw,
        try_cast(nullif(due_date, '') as timestamp)                   as due_at,
        try_cast(nullif(resolution_action_updated_date, '') as timestamp) as resolution_updated_at,
        nullif(trim(agency), '')                                      as agency,
        nullif(trim(complaint_type), '')                              as complaint_type_raw,
        nullif(trim(descriptor), '')                                  as descriptor,
        nullif(trim(status), '')                                      as status,
        nullif(trim(incident_zip), '')                                as zip_raw,
        upper(nullif(trim(borough), ''))                              as borough_raw,
        nullif(trim(community_board), '')                             as community_board,
        upper(nullif(trim(open_data_channel_type), ''))               as channel,
        try_cast(nullif(latitude, '') as double)                      as latitude_raw,
        try_cast(nullif(longitude, '') as double)                     as longitude_raw
    from deduped
),

complaint_spellings as (
    -- Complaint types have case variants ("HEAT/HOT WATER" vs "Heat/Hot Water").
    -- Map every variant to its most common spelling.
    select
        lower(complaint_type_raw)                                      as complaint_key,
        arg_max(complaint_type_raw, n)                                 as complaint_type
    from (
        select complaint_type_raw, count(*) as n
        from typed
        where complaint_type_raw is not null
        group by 1
    )
    group by 1
),

cleaned as (
    select
        typed.*,
        complaint_spellings.complaint_type,

        -- ZIPs arrive as "11375", "11375-1234", "N/A", "0", ...
        case
            when regexp_full_match(left(zip_raw, 5), '1(0[0-4]|1[0-6])[0-9]{2}')
                then left(zip_raw, 5)
        end                                                           as zip,

        case
            when borough_raw in ('MANHATTAN', 'BRONX', 'BROOKLYN', 'QUEENS', 'STATEN ISLAND')
                then borough_raw
        end                                                           as borough,

        -- NYC bounding box; anything outside is a geocoding error.
        case when latitude_raw  between 40.49 and 40.92
              and longitude_raw between -74.27 and -73.68 then latitude_raw  end as latitude,
        case when latitude_raw  between 40.49 and 40.92
              and longitude_raw between -74.27 and -73.68 then longitude_raw end as longitude,

        -- Placeholder dates (1900-01-01 etc.) and closures before creation are unusable.
        case when closed_at_raw >= created_at then closed_at_raw end as closed_at
    from typed
    left join complaint_spellings
        on lower(typed.complaint_type_raw) = complaint_spellings.complaint_key
)

select
    request_id,
    created_at,
    closed_at,
    due_at,
    resolution_updated_at,
    agency,
    complaint_type,
    descriptor,
    status,
    zip,
    borough,
    community_board,
    channel,
    latitude,
    longitude,

    date_diff('second', created_at, closed_at) / 3600.0               as resolution_hours,

    -- Data-quality flags (true = problem)
    request_id is null                                                 as dq_missing_id,
    created_at is null                                                 as dq_missing_created,
    closed_at_raw is not null and closed_at_raw < created_at           as dq_closed_before_created,
    status = 'Closed' and closed_at_raw is null                        as dq_closed_without_date,
    zip is null                                                        as dq_invalid_zip,
    borough is null                                                    as dq_missing_borough,
    latitude is null                                                   as dq_bad_coordinates,
    created_at > current_timestamp                                     as dq_future_created,
    closed_at is not null
        and date_diff('minute', created_at, closed_at) < {{ var('instant_close_minutes') }}
                                                                       as dq_instant_close
from cleaned
