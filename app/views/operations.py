"""Trends & forecast: monthly KPIs, cohort resolution curves and the demand forecast."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import ui

METRICS = {
    "Median time to close": ("median_resolution_hours", "Hours", None),
    "On-time rate": ("on_time_rate", "Share closed within the usual time", ".0%"),
    "Requests": ("requests", "Requests per month", ",.0f"),
}


def render() -> None:
    kpi = data.load("mart_kpi_monthly")
    cohort = data.load("mart_cohort_resolution")
    fc = data.load("forecast_weekly")
    backtest = data.load("forecast_backtest")
    boroughs = data.selected_boroughs()

    ui.page_header("Trends & forecast", "Is service getting better, and what is coming next?",
                   "Monthly performance by borough, how quickly each month's tickets get closed, "
                   "and expected demand for the next quarter.")

    # ---- Monthly trends -------------------------------------------------------------
    ui.section("Monthly performance by borough")
    metric = st.segmented_control("Measure", list(METRICS), default="Median time to close",
                                  label_visibility="collapsed") or "Median time to close"
    col, ytitle, fmt = METRICS[metric]
    t = data.complete_months(kpi).copy()
    t["month"] = pd.to_datetime(t["month"])
    fig = go.Figure()
    for b in [b for b in ui.BOROUGHS if b in boroughs]:
        s = t[t["borough"] == b].sort_values("month")
        fig.add_trace(go.Scatter(x=s["month"], y=s[col], name=ui.title(b), mode="lines+markers",
                                 line=dict(color=ui.BOROUGH_COLORS[b], width=2), marker=dict(size=6)))
    if col != "requests":
        s = t[t["borough"] == "CITYWIDE"].sort_values("month")
        fig.add_trace(go.Scatter(x=s["month"], y=s[col], name="Citywide", mode="lines",
                                 line=dict(color="#555", width=2, dash="dot")))
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(tickformat="%b %Y", dtick="M2")
    fig.update_yaxes(title=ytitle, tickformat=fmt)
    with st.container(border=True):
        ui.show(ui.style(fig, 400))
    st.caption("The current, incomplete month is left out.")

    # ---- Cohorts ------------------------------------------------------------------------
    ui.section("How fast do tickets get closed?",
               "Like customer-retention cohorts, but for tickets: each row is the month tickets were opened.")
    ui.how_to_read("Read across a row: the share of that month's tickets closed within 1, 3, 7… days. "
                   "<b>Darker = more closed.</b> Recent months end early because their tickets have not had that "
                   "many days yet, so they are left blank rather than shown as falsely low.")
    choice = st.segmented_control("Borough", ["CITYWIDE", *[b for b in ui.BOROUGHS if b in boroughs]],
                                  default="CITYWIDE", format_func=lambda b: "Citywide" if b == "CITYWIDE" else ui.title(b),
                                  label_visibility="collapsed") or "CITYWIDE"
    c = cohort[cohort["borough"] == choice].copy()
    c["order"] = pd.to_datetime(c["cohort_month"])
    z = c.pivot(index="order", columns="day_n", values="pct_closed").sort_index()
    zv = z.to_numpy()
    fig = go.Figure(go.Heatmap(
        z=zv, x=[f"{d} day{'s' if d > 1 else ''}" for d in z.columns], y=z.index.strftime("%b %Y"),
        colorscale=ui.SEQUENTIAL, zmin=0.4, zmax=1, xgap=3, ygap=3,
        colorbar=dict(title="", tickformat=".0%", thickness=12, outlinewidth=0),
        text=np.where(np.isnan(zv), "", np.vectorize(lambda v: f"{v:.0%}")(np.nan_to_num(zv))),
        texttemplate="%{text}", textfont=dict(size=12),
        hovertemplate="Opened in %{y}<br>%{z:.1%} closed within %{x}<extra></extra>",
    ))
    fig.update_xaxes(side="top", showgrid=False, tickfont=dict(color=ui.INK))
    fig.update_yaxes(type="category", autorange="reversed", showgrid=False, tickfont=dict(color=ui.INK))
    with st.container(border=True):
        ui.show(ui.style(fig, 90 + 28 * len(z), legend=False))

    # ---- Forecast -------------------------------------------------------------------------
    ui.section("Next quarter's demand",
               "A forecast of weekly requests for the next 13 weeks, to help plan staffing.")
    if fc.empty:
        st.info("The forecast needs at least 60 weeks of history.")
        return
    cats = backtest.sort_values("model_mape")["complaint_category"].tolist()
    cats = ["All requests"] + [x for x in cats if x != "All requests"]
    cat = st.selectbox("Complaint category", cats)
    f = fc[fc["complaint_category"] == cat]
    hist, fut = f[f["actual"].notna()], f[f["forecast"].notna()]
    row = backtest[backtest["complaint_category"] == cat].iloc[0]

    ui.how_to_read("Gray is what happened; the dashed blue line is the forecast and the shaded band is where the "
                   f"real number should fall 8 times out of 10. Tested on 13 weeks it had not seen, the forecast was off by "
                   f"<b>{row['model_mape']:.1%}</b> on average, versus {row['naive_mape']:.1%} for simply repeating last week.")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=pd.concat([fut["week_start"], fut["week_start"][::-1]]),
                             y=pd.concat([fut["upper_80"], fut["lower_80"][::-1]]),
                             fill="toself", fillcolor="rgba(37,125,224,0.14)", line_width=0,
                             hoverinfo="skip", name="80% range"))
    fig.add_trace(go.Scatter(x=hist["week_start"], y=hist["actual"], name="Actual",
                             line=dict(color="#7a7a7a", width=2)))
    fig.add_trace(go.Scatter(x=fut["week_start"], y=fut["forecast"], name="Forecast",
                             line=dict(color=ui.BLUE, width=2.5, dash="dash")))
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(title="Requests per week", rangemode="tozero", tickformat=",.0f")
    with st.container(border=True):
        ui.show(ui.style(fig, 400))

    a, b, c_, d = st.columns(4)
    with a:
        ui.kpi_card("Expected, next 13 weeks", f"{fut['forecast'].sum():,.0f}", "requests", "")
    with b:
        ui.kpi_card("Forecast error", f"{row['model_mape']:.1%}", "average, on unseen weeks", "")
    with c_:
        better = 1 - row["model_mape"] / row["naive_mape"]
        ui.kpi_card("vs. naive guess", f"{better:.0%} better", "than repeating last week", "")
    with d:
        ui.kpi_card("Range reliability", f"{row['interval_coverage_80']:.0%}", "of weeks fell in the 80% band", "")
    with st.expander("Forecast accuracy for every category"):
        st.dataframe(
            backtest.rename(columns={"complaint_category": "Category"}), hide_index=True, width="stretch",
            column_config={
                "model_mape": st.column_config.NumberColumn("Forecast error", format="percent"),
                "naive_mape": st.column_config.NumberColumn("Naive error", format="percent"),
                "seasonal_naive_mape": st.column_config.NumberColumn("Same-week-last-year error", format="percent"),
                "interval_coverage_80": st.column_config.NumberColumn("In 80% band", format="percent"),
                "weeks_of_history": st.column_config.NumberColumn("Weeks of history"),
                "beats_baselines": st.column_config.CheckboxColumn("Beats both baselines"),
            },
        )
