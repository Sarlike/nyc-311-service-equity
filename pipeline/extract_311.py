"""Extract NYC 311 service requests from the Socrata API into monthly Parquet files.

Incremental by design:
  * one file per creation month: data/raw/311/created_month=YYYY-MM.parquet
  * finished months that already exist are skipped
  * the trailing N months are always re-pulled, because tickets keep closing
    after they are created and the API updates them in place

Usage:
    python -m pipeline.extract_311                 # START_MONTH .. current month
    python -m pipeline.extract_311 --start 2026-01 --end 2026-03
"""
from __future__ import annotations

import argparse
import io
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

import pandas as pd
import requests

from pipeline import config

log = logging.getLogger("extract_311")
PAGE_SIZE = 50_000


def month_range(start: str, end: str) -> list[str]:
    months = pd.period_range(start=start, end=end, freq="M")
    return [str(m) for m in months]


def needs_download(month: str, today: date) -> bool:
    path = config.RAW_311_DIR / f"created_month={month}.parquet"
    if not path.exists():
        return True
    current = pd.Period(today, freq="M")
    return (current - pd.Period(month, freq="M")).n < config.REFRESH_TRAILING_MONTHS


def fetch_page(session: requests.Session, where: str, offset: int) -> pd.DataFrame:
    params = {
        "$select": ",".join(config.COLUMNS_311),
        "$where": where,
        "$order": "unique_key",
        "$limit": PAGE_SIZE,
        "$offset": offset,
    }
    for attempt in range(8):
        try:
            resp = session.get(config.SOCRATA_URL, params=params, timeout=180)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {resp.status_code}")
            resp.raise_for_status()
            return pd.read_csv(io.StringIO(resp.text), dtype=str, keep_default_na=False)
        except (requests.RequestException, pd.errors.ParserError) as exc:
            wait = min(2 ** attempt * 5, 120)
            log.warning("offset %s failed (%s); retry in %ss", offset, exc, wait)
            time.sleep(wait)
    raise RuntimeError(f"giving up on page at offset {offset} for {where}")


def extract_month(month: str) -> tuple[str, int]:
    period = pd.Period(month, freq="M")
    start = period.start_time.strftime("%Y-%m-%dT00:00:00")
    end = (period + 1).start_time.strftime("%Y-%m-%dT00:00:00")
    where = f"created_date >= '{start}' AND created_date < '{end}'"

    session = requests.Session()
    if config.SOCRATA_APP_TOKEN:
        session.headers["X-App-Token"] = config.SOCRATA_APP_TOKEN

    pages, offset = [], 0
    while True:
        page = fetch_page(session, where, offset)
        pages.append(page)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    df = pd.concat(pages, ignore_index=True)
    # Keep raw values as text: typing and cleaning happen in dbt staging,
    # where every rule is visible and tested.
    for col in config.COLUMNS_311:
        if col not in df.columns:
            df[col] = ""
    df = df[config.COLUMNS_311]
    df["_extracted_at"] = pd.Timestamp.utcnow().isoformat()

    config.RAW_311_DIR.mkdir(parents=True, exist_ok=True)
    final = config.RAW_311_DIR / f"created_month={month}.parquet"
    tmp = final.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False, compression="zstd")
    tmp.replace(final)  # atomic swap: a failed run never leaves half a month behind
    return month, len(df)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--start", default=config.START_MONTH)
    parser.add_argument("--end", default=str(pd.Period(date.today(), freq="M")))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    today = date.today()
    todo = [m for m in month_range(args.start, args.end) if needs_download(m, today)]
    log.info("%d month(s) to download: %s", len(todo), ", ".join(todo) or "none")

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(extract_month, m): m for m in todo}
        for fut in as_completed(futures):
            month, rows = fut.result()
            log.info("%s: %s rows", month, f"{rows:,}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
