"""Complaint types: the same complaint, compared across boroughs."""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import streamlit as st

import data
import ui


def render() -> None:
    cb = data.load("mart_complaint_borough")
    cat = data.selected_category()
    boroughs = [b for b in ui.BOROUGHS if b in data.selected_boroughs()]

    ui.page_header("Complaint types", "Same problem, different wait",
                   "The 25 most common complaints, and how long each borough takes to close them "
                   "compared with the citywide median for that exact complaint.")

    c = cb if cat == data.ALL else cb[cb["complaint_category"] == cat]
    if c.empty:
        st.info(f"None of the 25 most common complaint types are in “{cat}”. Pick another category in the sidebar.")
        return

    # ---- Heatmap --------------------------------------------------------------------
    ui.how_to_read(f"Each cell compares one borough with the citywide median for that complaint. "
                   f"<b>+50%</b> means it takes half as long again; <b>−30%</b> means 30% faster. {ui.wait_legend()}")
    order = c.groupby("complaint_type")["requests"].sum().sort_values().index.tolist()
    z = c.pivot(index="complaint_type", columns="borough", values="wait_index").reindex(index=order, columns=boroughs)
    hrs = c.pivot(index="complaint_type", columns="borough", values="median_resolution_hours").reindex(index=order, columns=boroughs)
    city_h = c.groupby("complaint_type")["city_median_hours"].first().reindex(order)
    zv = z.to_numpy()
    text = np.where(np.isnan(zv), "", np.vectorize(lambda v: f"{v - 1:+.0%}")(np.nan_to_num(zv, nan=1)))
    custom = np.dstack([np.vectorize(ui.hours_phrase)(hrs.to_numpy()),
                        np.repeat(np.vectorize(ui.hours_phrase)(city_h.to_numpy())[:, None], len(boroughs), axis=1),
                        np.vectorize(lambda v: ui.wait_phrase(v))(np.nan_to_num(zv, nan=1))])
    fig = go.Figure(go.Heatmap(
        z=np.log2(zv).clip(-ui.WAIT_CLIP, ui.WAIT_CLIP), x=[ui.title(b) for b in boroughs], y=order,
        colorscale=ui.DIVERGING, zmin=-ui.WAIT_CLIP, zmax=ui.WAIT_CLIP, xgap=3, ygap=3, customdata=custom,
        colorbar=ui.wait_colorbar(), text=text, texttemplate="%{text}", textfont=dict(size=12),
        hovertemplate="<b>%{y}</b> · %{x}<br>Waits %{customdata[2]}<br>"
                      "Median %{customdata[0]} vs %{customdata[1]} citywide<extra></extra>",
    ))
    fig.update_xaxes(side="top", showgrid=False, tickfont=dict(size=13, color=ui.INK))
    fig.update_yaxes(showgrid=False, tickfont=dict(color=ui.INK))
    with st.container(border=True):
        ui.show(ui.style(fig, 120 + 30 * len(order), legend=False))

    # ---- Drill-down -------------------------------------------------------------------
    ui.section("Look at one complaint", "Typical time to close, by borough, against the citywide median.")
    pick = st.selectbox("Complaint type", order[::-1])
    d = c[(c["complaint_type"] == pick) & c["borough"].isin(boroughs)].copy()
    d["Borough"] = d["borough"].map(ui.title)
    d = d.sort_values("median_resolution_hours")
    city_med = float(d["city_median_hours"].iloc[0])

    left, right = st.columns([1.6, 1])
    with left, st.container(border=True):
        fig = go.Figure(go.Bar(
            x=d["median_resolution_hours"], y=d["Borough"], orientation="h",
            marker=dict(color=[ui.direction_color(v) for v in d["wait_index"]], cornerradius=4,
                        line=dict(width=0)),
            text=d["median_resolution_hours"].map(ui.hours_phrase), textposition="outside", cliponaxis=False,
            customdata=np.stack([d["wait_index"].map(ui.wait_phrase), d["requests"]], axis=1),
            hovertemplate="<b>%{y}</b><br>Median %{text}<br>Waits %{customdata[0]}"
                          "<br>%{customdata[1]:,} requests<extra></extra>",
        ))
        fig.add_vline(x=city_med, line_dash="dot", line_color="#555",
                      annotation_text=f"City median {ui.hours_phrase(city_med)}",
                      annotation_position="top", annotation_font_color=ui.INK_2)
        fig.update_xaxes(title="Median hours to close", range=[0, float(d["median_resolution_hours"].max()) * 1.25])
        fig.update_yaxes(showgrid=False)
        fig = ui.style(fig, 320, legend=False)
        fig.update_layout(margin=dict(t=40))
        ui.show(fig)
    with right:
        slow, fast = d.iloc[-1], d.iloc[0]
        ui.insight_card("Slowest borough", ui.title(slow["borough"]),
                        f"Median {ui.hours_phrase(slow['median_resolution_hours'])}: waits "
                        f"{ui.wait_phrase(slow['wait_index'])} than the city.")
        ui.insight_card("Fastest borough", ui.title(fast["borough"]),
                        f"Median {ui.hours_phrase(fast['median_resolution_hours'])}: "
                        f"{ui.wait_phrase(fast['wait_index'])} than the city.")
