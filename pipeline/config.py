"""Shared paths and settings for the pipeline."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("NYC311_DATA_DIR", ROOT / "data")).resolve()

RAW_311_DIR = DATA_DIR / "raw" / "311"
RAW_CENSUS_DIR = DATA_DIR / "raw" / "census"
WAREHOUSE_PATH = DATA_DIR / "warehouse" / "nyc311.duckdb"
MARTS_DIR = DATA_DIR / "marts"          # small, committed outputs the dashboard reads
DBT_DIR = ROOT / "dbt"

# First month of history to load. ~350k requests per month.
START_MONTH = os.environ.get("NYC311_START_MONTH", "2025-01")

# Months closer to today than this are re-downloaded on every run, because
# open tickets get closed (and closed_date filled in) after the fact.
REFRESH_TRAILING_MONTHS = int(os.environ.get("NYC311_REFRESH_MONTHS", "2"))

SOCRATA_URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
SOCRATA_APP_TOKEN = os.environ.get("SOCRATA_APP_TOKEN")  # optional, raises rate limits
CENSUS_API_KEY = os.environ.get("CENSUS_API_KEY")        # optional, free at api.census.gov

# Only the columns the models use: keeps downloads ~3x smaller than SELECT *.
COLUMNS_311 = [
    "unique_key",
    "created_date",
    "closed_date",
    "due_date",
    "resolution_action_updated_date",
    "agency",
    "complaint_type",
    "descriptor",
    "status",
    "incident_zip",
    "borough",
    "community_board",
    "open_data_channel_type",
    "latitude",
    "longitude",
]
