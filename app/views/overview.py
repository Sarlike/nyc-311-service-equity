"""Overview: the headline finding, KPIs and how each borough compares."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import ui


def _period_change(series: pd.DataFrame, col: str, weight: str | None = None) -> tuple[float, float | None]:
    """Value over the last 3 complete months, and % change vs the same months a year earlier."""
    s = series.set_index(pd.to_datetime(series["month"])).sort_index()
    last = s.tail(3)
    prior = s[s.index.isin(last.index - pd.DateOffset(years=1))]

    def agg(df):
        if df.empty:
            return np.nan
        return np.average(df[col], weights=df[weight]) if weight else df[col].sum()

    now, before = agg(last), agg(prior)
    change = (now / before - 1) if len(prior) == 3 and before else None
    return now, change


def render() -> None:
    kpi = data.load("mart_kpi_monthly")
    eq = data.load("mart_equity_by_category")
    cb = data.load("mart_complaint_borough")
    zip_eq = data.load("mart_zip_equity")
    cohort = data.load("mart_cohort_resolution")
    fc = data.load("forecast_weekly")
    meta = data.meta()
    cat = data.selected_category()
    cat_words = "problems" if cat == data.ALL else f"{cat.lower()} problems"

    # ---- Hero: the headline, written from the data -------------------------------
    boro = eq[(eq["geo_level"] == "borough") & (eq["complaint_category"] == cat)].sort_values("wait_index")
    worst, best = boro.iloc[-1], boro.iloc[0]
    headline = (f"{ui.title(worst['geo_id'])} residents wait "
                f"<u>{ui.wait_phrase(worst['wait_index'])}</u> than the rest of New York for the same {cat_words}.")
    body = (f"Every 311 ticket is compared with the citywide time to close the <b>same type of complaint</b>, "
            f"so no area looks slow just because it reports harder problems. "
            f"{ui.title(best['geo_id'])} is served fastest: {ui.wait_phrase(best['wait_index'])}.")
    n_areas = len(eq[(eq["geo_level"] == "area") & (eq["complaint_category"] == data.ALL)])
    ui.hero(
        f"NYC 311 service requests · {meta['data_from']:%b %Y} – {meta['data_as_of']:%b %Y}",
        headline, body,
        [f"{int(meta['fact_rows']):,} requests analysed", f"{n_areas} neighborhoods compared",
         "Updated weekly"],
    )

    # ---- KPI cards -----------------------------------------------------------------
    city = data.complete_months(kpi[kpi["borough"] == "CITYWIDE"]).sort_values("month")
    x = pd.to_datetime(city["month"])
    req, req_chg = _period_change(city, "requests")
    med, med_chg = _period_change(city, "median_resolution_hours", "requests")
    ontime, ontime_chg = _period_change(city, "on_time_rate", "requests")
    ontime_pts = None
    if ontime_chg is not None:
        prior_ontime = ontime / (1 + ontime_chg)
        ontime_pts = ontime - prior_ontime

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        ui.kpi_card("Requests · last 3 months", f"{req / 1e6:.2f}M" if req >= 1e6 else f"{req:,.0f}",
                    "monthly trend below", ui.delta_chip(req_chg, higher_is_better=False),
                    x, city["requests"].to_numpy())
    with c2:
        ui.kpi_card("Median time to close", ui.hours_phrase(med), "typical ticket",
                    ui.delta_chip(med_chg, higher_is_better=False), x, city["median_resolution_hours"].to_numpy())
    with c3:
        ui.kpi_card("On-time rate", f"{ontime:.0%}", "closed within the usual time",
                    ui.delta_chip(ontime_pts * 100, higher_is_better=True, fmt="{:+.1f} pts") if ontime_pts is not None else "",
                    x, city["on_time_rate"].to_numpy())
    with c4:
        spread = zip_eq["wait_index"].quantile(0.9) / zip_eq["wait_index"].quantile(0.1)
        ui.kpi_card("Gap between areas", f"{spread:.1f}×", "slowest 10% vs fastest 10% of areas", "")

    # ---- Borough comparison --------------------------------------------------------
    ui.section("How each borough compares",
               f"Time to close the same {cat_words}, relative to the citywide norm.")
    ui.how_to_read(f"Bars to the right of the line mean residents wait <b>longer</b> than the city for the same "
                   f"kind of problem; bars to the left mean <b>faster</b>. Thin whiskers show the 95% confidence range. "
                   f"{ui.wait_legend()}")
    b = boro.copy()
    b["name"] = b["geo_id"].map(ui.title)
    b["phrase"] = b["wait_index"].map(ui.wait_phrase)
    b["x"] = b["wait_index"] - 1
    fig = go.Figure(go.Bar(
        x=b["x"], y=b["name"], orientation="h", base=0,
        marker=dict(color=[ui.direction_color(v) for v in b["wait_index"]], cornerradius=4,
                    line=dict(width=0)),
        error_x=dict(type="data", symmetric=False, array=b["wait_index_ci_high"] - b["wait_index"],
                     arrayminus=b["wait_index"] - b["wait_index_ci_low"], color="#888", thickness=1.2, width=4),
        text=[" " + t + " " for t in b["phrase"]], textposition="outside", cliponaxis=False,
        customdata=np.stack([b["phrase"], b["on_time_rate"], b["requests"]], axis=1),
        hovertemplate="<b>%{y}</b><br>Waits %{customdata[0]}<br>On time: %{customdata[1]:.0%}"
                      "<br>%{customdata[2]:,} requests<extra></extra>",
    ))
    lim = max(0.15, float(b["x"].abs().max()) * 1.45)
    fig.add_vline(x=0, line_color="#555", line_width=1.5)
    fig.update_xaxes(range=[-lim, lim], tickformat="+.0%", title="Wait compared with the city (0% = typical)")
    fig.update_yaxes(showgrid=False)
    with st.container(border=True):
        ui.show(ui.style(fig, 330, legend=False))

    # ---- Takeaways -------------------------------------------------------------------
    ui.section("Key takeaways")
    t1, t2, t3, t4 = st.columns(4)
    big = cb[cb["requests"] >= 1000].sort_values("wait_index", ascending=False)
    if not big.empty:
        r = big.iloc[0]
        with t1:
            ui.insight_card("Biggest gap", f"{r['wait_index']:.1f}× as long",
                            f"<b>{r['complaint_type']}</b> complaints in {ui.title(r['borough'])} take "
                            f"{ui.hours_phrase(r['median_resolution_hours'])} to close, vs "
                            f"{ui.hours_phrase(r['city_median_hours'])} citywide.")
    with t2:
        ui.insight_card("Neighborhood gap", f"{spread:.1f}×",
                        "Residents of the slowest-served 10% of neighborhoods wait this many times as long "
                        "as the fastest 10%, for the same complaints.")
    cw = cohort[(cohort["borough"] == "CITYWIDE") & (cohort["day_n"] == 7)].dropna(subset=["pct_closed"])
    if not cw.empty:
        r = cw.sort_values("cohort_month").iloc[-1]
        with t3:
            ui.insight_card("Speed", f"{r['pct_closed']:.0%} in a week",
                            f"Share of tickets opened in {pd.Timestamp(r['cohort_month']):%B %Y} that were "
                            f"closed within 7 days (auto-closures excluded).")
    if not fc.empty:
        allreq = fc[(fc["complaint_category"] == "All requests") & fc["forecast"].notna()]
        with t4:
            ui.insight_card("Next quarter", f"{allreq['forecast'].sum() / 1e6:.2f}M",
                            f"Requests expected over the next 13 weeks "
                            f"(peak week of {pd.Timestamp(allreq.loc[allreq['forecast'].idxmax(), 'week_start']):%d %b}). "
                            f"See Trends & forecast.")
    else:
        with t4:
            ui.insight_card("Next quarter", "–", "Forecast needs 60+ weeks of history.")
