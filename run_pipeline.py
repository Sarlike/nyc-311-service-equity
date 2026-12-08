"""Run the whole pipeline end to end.

    python run_pipeline.py                 # extract -> dbt build -> export -> analysis
    python run_pipeline.py --skip-extract  # rebuild from data already on disk
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys

from pipeline import config

log = logging.getLogger("pipeline")


def step(name: str, args: list[str]) -> None:
    log.info("=== %s ===", name)
    env = {**os.environ, "NYC311_DATA_DIR": str(config.DATA_DIR), "PYTHONIOENCODING": "utf-8"}
    subprocess.run(args, check=True, cwd=config.ROOT, env=env)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-extract", action="store_true")
    args = parser.parse_args()
    py = sys.executable
    config.WAREHOUSE_PATH.parent.mkdir(parents=True, exist_ok=True)

    if not args.skip_extract:
        step("Extract 311 requests", [py, "-m", "pipeline.extract_311"])
    step("Extract Census demographics", [py, "-m", "pipeline.extract_census"])
    step("dbt build (models + data tests)", [
        py, "-c", "from dbt.cli.main import cli; cli()", "build",
        "--project-dir", str(config.DBT_DIR), "--profiles-dir", str(config.DBT_DIR),
    ])
    step("Export marts", [py, "-m", "analysis.export_marts"])
    step("Customer (ZIP) segmentation", [py, "-m", "analysis.segmentation"])
    step("Demand forecast", [py, "-m", "analysis.forecast"])
    log.info("Done. Start the dashboard with: streamlit run app/streamlit_app.py")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
