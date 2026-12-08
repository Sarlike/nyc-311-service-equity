"""Neighborhoods: a lookup scorecard, the equity map, rankings and segments."""
from __future__ import annotations

import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import data
import ui


def _scorecard(eq_all, area_cat, labels, hoods, code: str) -> None:
    row = eq_all.set_index("geo_id").loc[code]
    ranked = eq_all.sort_values("wait_index", ascending=False).reset_index(drop=True)
    rank = int(ranked.index[ranked["geo_id"] == code][0]) + 1
    color = ui.diverging_color(row["wait_index"])
    if abs(row["wait_index"] - 1) >= 0.03:
        color_txt = ui.BAD_TEXT if row["wait_index"] > 1 else ui.BLUE_DARK
    else:
        color_txt = ui.INK

    left, right = st.columns([1, 1.35])
    with left, st.container(border=True):
        st.markdown(
            f'<div style="font-weight:650;font-size:1.05rem">{hoods.get(code, ui.title(row["borough"]))}</div>'
            f'<div class="muted">ZIP {labels.get(code, code)} · {ui.title(row["borough"])}</div>'
            f'<div class="score-big" style="color:{color_txt}">Waits {ui.wait_phrase(row["wait_index"])}</div>'
            f'<div class="muted">than the city, for the same complaints · '
            f'<b>#{rank}</b> slowest of {len(ranked)} areas</div>'
            f'<div style="height:6px;border-radius:3px;margin:.8rem 0 1rem;background:{color}"></div>',
            unsafe_allow_html=True,
        )
        a, b, c = st.columns(3)
        a.metric("Requests", f"{int(row['requests']):,}")
        b.metric("On-time rate", f"{row['on_time_rate']:.0%}")
        c.metric("Median time", ui.hours_phrase(row["median_resolution_hours"]))
        boro = eq_all[eq_all["borough"] == row["borough"]]["wait_index"].median()
        st.markdown(
            f'<div class="muted" style="margin-top:.4rem">Most common complaint: <b>{row["top_complaint_type"]}</b></div>'
            f'<div class="muted">Typical area in {ui.title(row["borough"])}: waits {ui.wait_phrase(boro)}</div>',
            unsafe_allow_html=True)

    with right, st.container(border=True):
        st.markdown("**Where this area is slow or fast, by kind of problem**")
        d = area_cat[(area_cat["geo_id"] == code) & (area_cat["complaint_category"] != data.ALL)]
        d = d.sort_values("wait_index")
        fig = go.Figure(go.Bar(
            x=np.log2(d["wait_index"]), y=d["complaint_category"], orientation="h",
            marker=dict(color=[ui.direction_color(v) for v in d["wait_index"]], cornerradius=4,
                        line=dict(width=0)),
            text=d["wait_index"].map(lambda v: ui.wait_phrase(v, short=True)), textposition="outside",
            cliponaxis=False, customdata=d[["requests"]],
            hovertemplate="<b>%{y}</b><br>%{text}<br>%{customdata[0]:,} requests<extra></extra>",
        ))
        fig.add_vline(x=0, line_color="#555", line_width=1.5)
        if len(d):
            ui.ratio_axis(fig, d["wait_index"], title="Compared with the city, same complaints")
        fig.update_yaxes(showgrid=False)
        ui.show(ui.style(fig, 300, legend=False))


def render() -> None:
    eq = data.load("mart_equity_by_category")
    zip_eq = data.load("mart_zip_equity")
    segments = data.load("zip_segments")
    profiles = data.load("segment_profiles")
    labels = data.area_labels()
    hoods = data.neighborhoods()
    cat = data.selected_category()
    boroughs = data.selected_boroughs()

    ui.page_header("Neighborhoods", "How is your neighborhood served?",
                   "Look up any ZIP code, or explore the map. Every area is compared with the citywide time "
                   "to close <b>the same kinds of complaints</b>.")

    area_cat = eq[eq["geo_level"] == "area"].copy()
    area_cat["borough"] = area_cat["geo_id"].map(zip_eq.set_index("modzcta")["borough"])
    eq_all = area_cat[area_cat["complaint_category"] == data.ALL].merge(
        zip_eq[["modzcta", "top_complaint_type"]], left_on="geo_id", right_on="modzcta")

    # ---- Lookup ---------------------------------------------------------------------
    options = eq_all.sort_values("geo_id")["geo_id"].tolist()
    default = eq_all.sort_values("wait_index", ascending=False)["geo_id"].iloc[0]
    code = st.selectbox(
        "Find your area by ZIP code or neighborhood", options, index=options.index(default),
        format_func=lambda z: f"{labels.get(z, z)}  ·  {hoods.get(z, '')}  ·  "
                              f"{ui.title(eq_all.set_index('geo_id').loc[z, 'borough'])}",
        help="Type a ZIP or a neighborhood name to search. Some areas combine several small ZIPs. "
             "Neighborhoods are NYC Health's UHF groupings of ZIP codes.",
    )
    _scorecard(eq_all, area_cat, labels, hoods, code)

    # ---- Map --------------------------------------------------------------------------
    cat_words = "all complaints" if cat == data.ALL else f"{cat.lower()} complaints"
    ui.section("The map", f"Showing <b>{cat_words}</b>. Change the category or boroughs in the sidebar.")
    ui.how_to_read(f"Each shape is a ZIP-code area. {ui.wait_legend()}. "
                   "Gray areas are typical; blank areas have too few closed tickets to judge.")
    m = area_cat[(area_cat["complaint_category"] == cat) & area_cat["borough"].isin(boroughs)].copy()
    m["log2"] = np.log2(m["wait_index"]).clip(-ui.WAIT_CLIP, ui.WAIT_CLIP)
    m["Wait"] = m["wait_index"].map(ui.wait_phrase)
    m["ZIP"] = m["geo_id"].map(labels)
    m["Neighborhood"] = m["geo_id"].map(hoods)
    m["Area"] = m["Neighborhood"].fillna("") + " · ZIP " + m["ZIP"].astype(str)
    m["Borough"] = m["borough"].map(ui.title)
    fig = px.choropleth_map(
        m, geojson=data.geojson(), locations="geo_id", featureidkey="properties.modzcta",
        color="log2", color_continuous_scale=ui.DIVERGING, range_color=(-ui.WAIT_CLIP, ui.WAIT_CLIP),
        map_style="carto-positron", zoom=9.9, center={"lat": 40.703, "lon": -73.94}, opacity=0.82,
        hover_name="Area", hover_data={"log2": False, "geo_id": False, "Wait": True, "Borough": True,
                                      "requests": ":,", "on_time_rate": ":.0%"},
        labels={"requests": "Requests", "on_time_rate": "On time"},
    )
    fig.update_coloraxes(colorbar=ui.wait_colorbar())
    fig.update_traces(marker_line_width=0.6, marker_line_color="white")
    with st.container(border=True):
        ui.show(ui.style(fig, 640, legend=False))

    # ---- Rankings -----------------------------------------------------------------------
    ui.section("Ranking", f"All areas for {cat_words}, slowest first. Click a column header to sort.")
    t = m.sort_values("wait_index", ascending=False)[
        ["ZIP", "Neighborhood", "Borough", "wait_index", "wait_index_ci_low", "wait_index_ci_high", "on_time_rate", "requests"]]
    t["Waits"] = t["wait_index"].map(ui.wait_phrase)
    t["Range"] = [f"{lo:.2f}–{hi:.2f}×" for lo, hi in zip(t["wait_index_ci_low"], t["wait_index_ci_high"])]
    st.dataframe(
        t[["ZIP", "Neighborhood", "Borough", "Waits", "wait_index", "Range", "on_time_rate", "requests"]],
        hide_index=True, width="stretch", height=380,
        column_config={
            "wait_index": st.column_config.NumberColumn("Wait index", format="%.2f×",
                                                        help="1.00 = typical for the same complaints"),
            "Range": st.column_config.TextColumn("95% range"),
            "on_time_rate": st.column_config.ProgressColumn("On-time rate", format="percent", min_value=0, max_value=1),
            "requests": st.column_config.NumberColumn("Requests", format="localized"),
        },
    )

    # ---- Segments -------------------------------------------------------------------------
    if not profiles.empty:
        ui.section("Neighborhood types",
                   "Areas grouped by what residents complain about and how well they are served (k-means clustering).")
        p = profiles.sort_values("wait_index", ascending=False).reset_index(drop=True)
        cols = st.columns(len(p))
        for col, (_, r) in zip(cols, p.iterrows()):
            with col:
                name, _, service = r["segment"].partition(" · ")
                ui.insight_card(
                    f"{int(r['zips'])} areas", f"Waits {ui.wait_phrase(r['wait_index'], short=True)}",
                    f"<b>{name}</b><br>{r['distinctive_category']} make up {r['distinctive_share']:.0%} of "
                    f"requests here, vs {r['city_share']:.0%} citywide. On time: {r['on_time_rate']:.0%}.")
        with st.expander("Which segment is each area in?"):
            s = segments.copy()
            s["ZIP"] = s["modzcta"].map(labels)
            s["Neighborhood"] = s["modzcta"].map(hoods)
            s["Borough"] = s["borough"].map(ui.title)
            st.dataframe(s[["ZIP", "Neighborhood", "Borough", "segment", "wait_index", "top_complaint_type"]]
                         .rename(columns={"segment": "Segment", "top_complaint_type": "Top complaint"}),
                         hide_index=True, width="stretch",
                         column_config={"wait_index": st.column_config.NumberColumn("Wait index", format="%.2f×")})
