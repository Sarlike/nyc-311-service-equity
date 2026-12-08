"""Copy the dashboard-sized dbt marts out of DuckDB into small Parquet files.

The warehouse holds millions of rows and is not committed. The marts are a few
MB, so they are committed to the repo: the dashboard runs from them without
anyone having to rerun the pipeline.
"""
from __future__ import annotations

import json
import logging

import duckdb

from pipeline import config

log = logging.getLogger("export_marts")

MARTS = [
    "mart_kpi_monthly",
    "mart_zip_equity",
    "mart_equity_by_category",
    "mart_cohort_resolution",
    "mart_weekly_volume",
    "mart_complaint_borough",
    "dq_summary",
    "dim_complaint_type",
    "dim_agency",
]


def main() -> None:
    config.MARTS_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.WAREHOUSE_PATH), read_only=True)
    for table in MARTS:
        out = config.MARTS_DIR / f"{table}.parquet"
        con.execute(f"copy (select * from main.{table}) to '{out.as_posix()}' (format parquet)")
        n = con.execute(f"select count(*) from main.{table}").fetchone()[0]
        log.info("%s: %s rows", table, f"{n:,}")

    # Complaint-category share per ZIP area: segmentation features.
    out = config.MARTS_DIR / "zip_complaint_mix.parquet"
    con.execute(f"""
        copy (
            select z.modzcta, d.complaint_category, count(*) as requests
            from main.fct_service_requests f
            join main.dim_complaint_type d using (complaint_type)
            join main.dim_zip z using (zip)
            where z.modzcta is not null
            group by all
        ) to '{out.as_posix()}' (format parquet)
    """)

    # As-of timestamp, row counts and dbt test results, shown in the dashboard.
    meta = con.execute("""
        select max(created_at) as data_as_of,
               min(created_at) as data_from,
               count(*)        as fact_rows,
               now()           as built_at
        from main.fct_service_requests
    """).df()
    con.close()
    run_results = config.DBT_DIR / "target" / "run_results.json"
    tests = [r for r in json.loads(run_results.read_text())["results"]
             if r["unique_id"].startswith("test.")] if run_results.exists() else []
    meta["tests_total"] = len(tests) or None
    meta["tests_passed"] = sum(r["status"] == "pass" for r in tests) if tests else None
    meta.to_parquet(config.MARTS_DIR / "metadata.parquet", index=False)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
