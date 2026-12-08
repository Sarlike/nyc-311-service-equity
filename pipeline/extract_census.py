"""Extract ACS 5-year demographics by ZIP code tabulation area (ZCTA) for NYC.

Needs a free key from https://api.census.gov/data/key_signup.html in the
CENSUS_API_KEY environment variable. Without one, an empty file with the
right schema is written so the rest of the pipeline still runs; per-capita
and income-based metrics then come out empty.
"""
from __future__ import annotations

import logging

import pandas as pd
import requests

from pipeline import config

log = logging.getLogger("extract_census")

ACS_YEAR = 2023
VARIABLES = {
    "B01003_001E": "population",
    "B19013_001E": "median_household_income",
    "B17001_001E": "poverty_universe",
    "B17001_002E": "population_below_poverty",
    "B25003_001E": "occupied_housing_units",
    "B25003_003E": "renter_occupied_units",
}
NYC_ZIP_PREFIXES = ("100", "101", "102", "103", "104", "110", "111", "112", "113", "114", "116")
OUT = config.RAW_CENSUS_DIR / "acs_zcta.parquet"


def empty_frame() -> pd.DataFrame:
    return pd.DataFrame({"zcta": pd.Series(dtype=str), **{v: pd.Series(dtype="float64") for v in VARIABLES.values()}})


def main() -> None:
    config.RAW_CENSUS_DIR.mkdir(parents=True, exist_ok=True)
    if not config.CENSUS_API_KEY:
        if not OUT.exists():
            empty_frame().to_parquet(OUT, index=False)
        log.warning("CENSUS_API_KEY not set: skipping Census download (existing file kept)")
        return

    resp = requests.get(
        f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5",
        params={
            "get": ",".join(VARIABLES),
            "for": "zip code tabulation area:*",
            "key": config.CENSUS_API_KEY,
        },
        timeout=120,
    )
    resp.raise_for_status()
    header, *rows = resp.json()
    df = pd.DataFrame(rows, columns=header).rename(columns={"zip code tabulation area": "zcta", **VARIABLES})
    df = df[df["zcta"].str.startswith(NYC_ZIP_PREFIXES)]
    for col in VARIABLES.values():
        # The Census API uses large negative sentinels (e.g. -666666666) for "not available".
        df[col] = pd.to_numeric(df[col], errors="coerce").where(lambda s: s >= 0)
    df[["zcta", *VARIABLES.values()]].to_parquet(OUT, index=False)
    log.info("wrote %d NYC ZCTAs to %s", len(df), OUT)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
