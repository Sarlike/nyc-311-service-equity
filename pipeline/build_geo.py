"""Download NYC's Modified ZIP Code Tabulation Area (MODZCTA) boundaries.

NYC publishes ZIP-like areas (dataset pri4-ifjk) that merge tiny ZIPs (single
buildings, PO boxes) into their neighbours, each with a population estimate.
They are the map geography for the equity analysis.

Writes (both small, committed):
  data/geo/modzcta.geojson          simplified boundaries for the dashboard map
  dbt/seeds/zip_to_modzcta.csv      ZIP -> MODZCTA lookup with population
"""
from __future__ import annotations

import csv
import json
import logging

import requests

from pipeline import config

log = logging.getLogger("build_geo")
URL = "https://data.cityofnewyork.us/resource/pri4-ifjk.geojson?$limit=1000"


def round_coords(coords, ndigits=5):
    if isinstance(coords[0], (int, float)):
        return [round(c, ndigits) for c in coords]
    return [round_coords(c, ndigits) for c in coords]


def main() -> None:
    data = requests.get(URL, timeout=120).json()
    features, rows = [], []
    for f in data["features"]:
        p = f["properties"]
        if p["modzcta"] == "99999":       # placeholder area, not a real place
            continue
        features.append({
            "type": "Feature",
            "id": p["modzcta"],
            "properties": {"modzcta": p["modzcta"], "label": p["label"], "pop_est": int(float(p["pop_est"]))},
            "geometry": {"type": f["geometry"]["type"], "coordinates": round_coords(f["geometry"]["coordinates"])},
        })
        for z in p["zcta"].split(","):
            rows.append({"zip": z.strip(), "modzcta": p["modzcta"], "modzcta_population": int(float(p["pop_est"]))})

    out_geo = config.ROOT / "data" / "geo" / "modzcta.geojson"
    out_geo.parent.mkdir(parents=True, exist_ok=True)
    out_geo.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")))

    out_seed = config.DBT_DIR / "seeds" / "zip_to_modzcta.csv"
    with out_seed.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["zip", "modzcta", "modzcta_population"])
        w.writeheader()
        w.writerows(sorted({r["zip"]: r for r in rows}.values(), key=lambda r: r["zip"]))
    log.info("wrote %d areas and %d ZIP mappings", len(features), len(rows))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
