"""Data access for the dashboard. Reads only the small committed marts."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
MARTS = ROOT / "data" / "marts"
GEO = ROOT / "data" / "geo" / "modzcta.geojson"
ALL = "All complaints"


@st.cache_data
def _read(path: str, mtime: float) -> pd.DataFrame:
    # mtime is part of the cache key: a refreshed file is re-read, not served stale.
    return pd.read_parquet(path)


def nice_name(text):
    """'HEAT/HOT WATER' -> 'Heat/Hot Water'; already mixed-case names are left alone."""
    return text.title() if isinstance(text, str) and text.isupper() else text


def load(name: str) -> pd.DataFrame:
    path = MARTS / f"{name}.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = _read(str(path), path.stat().st_mtime).copy()
    for col in ("complaint_type", "top_complaint_type"):
        if col in df.columns:
            df[col] = df[col].map(nice_name)
    return df


@st.cache_data
def geojson(mtime: float = GEO.stat().st_mtime if GEO.exists() else 0) -> dict:
    return json.loads(GEO.read_text())


def area_labels() -> dict[str, str]:
    """modzcta -> 'ZIPs covered' label from the boundary file."""
    return {f["properties"]["modzcta"]: f["properties"]["label"] for f in geojson()["features"]}


def neighborhoods() -> dict[str, str]:
    """modzcta -> NYC Health (UHF) neighborhood name."""
    eq = load("mart_zip_equity")
    if "neighborhood" not in eq:
        return {}
    return dict(zip(eq["modzcta"], eq["neighborhood"]))


def meta() -> dict:
    m = load("metadata")
    return m.iloc[0].to_dict() if not m.empty else {}


def as_of() -> pd.Timestamp:
    return pd.Timestamp(meta()["data_as_of"])


def complete_months(df: pd.DataFrame) -> pd.DataFrame:
    """Drop the current, partial month."""
    cutoff = as_of().to_period("M").start_time
    return df[pd.to_datetime(df["month"]) < cutoff]


def selected_boroughs() -> list[str]:
    return st.session_state.get("boroughs") or ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"]


def selected_category() -> str:
    return st.session_state.get("category") or ALL
