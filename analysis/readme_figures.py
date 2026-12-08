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


if __name__ == "__main__":
    equity_map()
