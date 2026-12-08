-- Data-quality scorecard: one row per check, with how many raw rows fail it.
-- Published in the dashboard so readers can see how far to trust each metric.

with s as (
    select * from {{ ref('stg_311_requests') }}
),

checks as (
    select 'Missing request ID'                as check_name, 'completeness' as dimension, count(*) filter (where dq_missing_id) as failing_rows, count(*) as total_rows, 'Row dropped from the fact table' as handling from s
    union all
    select 'Missing created date',             'completeness', count(*) filter (where dq_missing_created),       count(*), 'Row dropped from the fact table' from s
    union all
    select 'Created date in the future',       'validity',     count(*) filter (where dq_future_created),        count(*), 'Row dropped from the fact table' from s
    union all
    select 'Closed before it was created',     'validity',     count(*) filter (where dq_closed_before_created), count(*), 'Closed date nulled; excluded from resolution KPIs' from s
    union all
    select 'Status Closed but no closed date', 'consistency',  count(*) filter (where dq_closed_without_date),   count(*), 'Treated as open; excluded from resolution KPIs' from s
    union all
    select 'Closed within 5 minutes (auto-closure)', 'validity', count(*) filter (where dq_instant_close),     count(*), 'Kept in volume; excluded from resolution KPIs' from s
    union all
    select 'Invalid or missing ZIP',           'validity',     count(*) filter (where dq_invalid_zip),           count(*), 'Excluded from ZIP-level analysis' from s
    union all
    select 'Missing borough',                  'completeness', count(*) filter (where dq_missing_borough),       count(*), 'Grouped as UNKNOWN' from s
    union all
    select 'Coordinates missing or outside NYC', 'validity',   count(*) filter (where dq_bad_coordinates),       count(*), 'Excluded from maps' from s
    union all
    select 'No agency due date',               'completeness', count(*) filter (where due_at is null),          count(*), 'Benchmark SLA used instead (citywide 75th percentile per type)' from s
    union all
    select 'Duplicate request ID in raw files', 'uniqueness',
           (select count(*) - count(distinct unique_key)
            from read_parquet('{{ var("data_dir") }}/raw/311/*.parquet', union_by_name = true)),
           (select count(*) from read_parquet('{{ var("data_dir") }}/raw/311/*.parquet', union_by_name = true)),
           'Latest extracted copy kept'
)

select
    check_name,
    dimension,
    failing_rows,
    total_rows,
    failing_rows / nullif(total_rows, 0)::double as failure_rate,
    handling
from checks
