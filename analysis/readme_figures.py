"""Render static figures for the README (the map needs WebGL in the app,
so it is drawn here with Plotly's geo projection and exported as PNG).

    pip install -r requirements-dev.txt
    python -m analysis.readme_figures
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from pipeline import config

sys.path.insert(0, str(config.ROOT / "app"))
import ui  # noqa: E402  (shared palette and wording)

OUT = config.ROOT / "docs" / "img"


def equity_map() -> None:
    geo = json.loads((config.ROOT / "data" / "geo" / "modzcta.geojson").read_text())
    eq = pd.read_parquet(config.MARTS_DIR / "mart_zip_equity.parquet")
    eq["log2"] = np.log2(eq["wait_index"]).clip(-ui.WAIT_CLIP, ui.WAIT_CLIP)
    boro = pd.read_parquet(config.MARTS_DIR / "mart_equity_by_category.parquet")
    boro = boro[(boro["geo_level"] == "borough") & (boro["complaint_category"] == "All complaints")]
    worst = boro.sort_values("wait_index").iloc[-1]
    spread = eq["wait_index"].quantile(0.9) / eq["wait_index"].quantile(0.1)

    fig = go.Figure(go.Choropleth(
        geojson=geo, featureidkey="properties.modzcta", locations=eq["modzcta"], z=eq["log2"],
        colorscale=ui.DIVERGING, zmin=-ui.WAIT_CLIP, zmax=ui.WAIT_CLIP,
        marker_line_color="white", marker_line_width=0.6, colorbar=ui.wait_colorbar(),
    ))
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(
        width=1150, height=940, paper_bgcolor="white", font=dict(family=ui.FONT, color=ui.INK),
        margin=dict(l=10, r=10, t=105, b=35),
        title=dict(
            text=(f"<b>Same problem, different wait</b><br><span style='font-size:16px;color:{ui.INK_2}'>"
                  f"NYC 311: time to close the same complaint types, by ZIP area · "
                  f"the slowest 10% of areas wait {spread:.1f}× as long as the fastest 10%</span>"),
            x=0.02, y=0.96, font=dict(size=26),
        ),
        annotations=[dict(
            text=f"Data: NYC Open Data 311, {len(eq)} areas · {ui.title(worst['geo_id'])} waits "
                 f"{ui.wait_phrase(worst['wait_index'])} than the city overall",
            x=0.02, y=0.01, xref="paper", yref="paper", showarrow=False,
            font=dict(size=13, color=ui.MUTED), xanchor="left",
        )],
    )
    OUT.mkdir(parents=True, exist_ok=True)
    fig.write_image(OUT / "equity_map.png", scale=2)
    print("wrote", OUT / "equity_map.png")


def share_card() -> None:
    """1280x640 card for LinkedIn posts and the GitHub social preview."""
    geo = json.loads((config.ROOT / "data" / "geo" / "modzcta.geojson").read_text())
    eq = pd.read_parquet(config.MARTS_DIR / "mart_zip_equity.parquet")
    eq["log2"] = np.log2(eq["wait_index"]).clip(-ui.WAIT_CLIP, ui.WAIT_CLIP)
    spread = eq["wait_index"].quantile(0.9) / eq["wait_index"].quantile(0.1)
    worst = eq.sort_values("wait_index").iloc[-1]
    meta = pd.read_parquet(config.MARTS_DIR / "metadata.parquet").iloc[0]

    fig = go.Figure(go.Choropleth(
        geojson=geo, featureidkey="properties.modzcta", locations=eq["modzcta"], z=eq["log2"],
        colorscale=ui.DIVERGING, zmin=-ui.WAIT_CLIP, zmax=ui.WAIT_CLIP, showscale=False,
        marker_line_color="white", marker_line_width=0.5,
    ))
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)",
                    projection_type="mercator", domain=dict(x=[0.46, 1.0], y=[0.06, 1.0]))

    def text(t, x, y, size, color=ui.INK, **kw):
        return dict(text=t, x=x, y=y, xref="paper", yref="paper", showarrow=False, xanchor="left",
                    yanchor="top", align="left", font=dict(size=size, color=color), **kw)

    stats = [
        (f"{spread:.1f}×", "as long a wait in the slowest-served 10% of<br>ZIP areas as in the fastest, for the same problems"),
        ("1.33×", "the city norm for NYPD-handled complaints in the<br>Bronx, across about 720,000 tickets"),
        (f"{worst['wait_index'] - 1:.0%}", f"longer waits in {worst['neighborhood'].split('–')[-1]} (ZIP {worst['modzcta']}),<br>the slowest area in the city"),
    ]
    ann = [
        text("NYC 311 · SERVICE EQUITY", 0.0, 0.97, 15, ui.BLUE_DARK),
        text("<b>Same problem,<br>different wait</b>", 0.0, 0.90, 46),
        text(f"{int(meta['fact_rows']) / 1e6:.1f} million service requests, "
             f"{pd.Timestamp(meta['data_from']):%b %Y} – {pd.Timestamp(meta['data_as_of']):%b %Y}",
             0.0, 0.62, 16, ui.MUTED),
    ]
    for i, (big, small) in enumerate(stats):
        y = 0.52 - i * 0.16
        ann.append(text(f"<b>{big}</b>", 0.0, y, 30, ui.BAD_TEXT))
        ann.append(text(small, 0.115, y - 0.005, 14, ui.INK_2))
    ann.append(text("Python · SQL · dbt · DuckDB · Streamlit", 0.0, 0.035, 13, ui.MUTED))
    ann.append(dict(text=f"<span style='color:{ui.BLUE_DARK}'>■</span> faster than the city   "
                         f"<span style='color:#b4b4b4'>■</span> typical   "
                         f"<span style='color:{ui.BAD_TEXT}'>■</span> slower",
                    x=0.99, y=0.02, xref="paper", yref="paper", showarrow=False, xanchor="right",
                    font=dict(size=13, color=ui.INK_2)))
    fig.update_layout(width=1280, height=640, paper_bgcolor="white", font=dict(family=ui.FONT, color=ui.INK),
                      margin=dict(l=56, r=24, t=40, b=30), annotations=ann)
    OUT.mkdir(parents=True, exist_ok=True)
    fig.write_image(OUT / "share_card.png", scale=2)
    print("wrote", OUT / "share_card.png")


if __name__ == "__main__":
    equity_map()
    share_card()
