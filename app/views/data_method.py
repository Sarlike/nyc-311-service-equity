"""Data & method: data quality scorecard, pipeline and methodology."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

import data
import ui

PIPELINE_DOT = """
digraph {
  rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.35;
  node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=15, color="#d0d7e2", fillcolor="#ffffff", margin="0.15,0.08"];
  edge [color="#8a96a8", arrowsize=0.7];
  api [label="NYC Open Data\\n311 API", fillcolor="#eef5fe"];
  geo [label="NYC ZIP areas\\n+ population", fillcolor="#eef5fe"];
  raw [label="Raw Parquet\\n(one file per month)"];
  stg [label="dbt staging\\nclean + flag"];
  fct [label="Star schema\\nfact + 4 dimensions"];
  marts [label="Marts\\nKPIs · equity · cohorts"];
  py [label="Python\\nsegments · forecast"];
  app [label="This dashboard", fillcolor="#257de0", fontcolor="white", color="#257de0"];
  api -> raw -> stg -> fct -> marts -> app;
  geo -> stg; marts -> py -> app;
}
"""


def render() -> None:
    dq = data.load("dq_summary")
    meta = data.meta()

    ui.page_header("Data & method", "Can these numbers be trusted?",
                   "Every raw row is checked. Nothing is silently dropped: each problem is counted, handled by an "
                   "explicit rule, and shown here.")

    a, b, c, d = st.columns(4)
    with a:
        ui.kpi_card("Rows checked", f"{int(dq['total_rows'].max()):,}", "raw service requests", "")
    with b:
        tests = meta.get("tests_passed")
        total = meta.get("tests_total")
        ui.kpi_card("Automated tests", f"{int(tests)}/{int(total)}" if total == total and total else "–",
                    "dbt tests passed on last build", "")
    with c:
        usable = 1 - dq.loc[dq["check_name"].str.startswith("Closed within 5"), "failure_rate"].sum()
        ui.kpi_card("Usable for timing", f"{usable:.0%}", "of tickets (rest are auto-closed)", "")
    with d:
        due = dq.loc[dq["check_name"] == "No agency due date", "failure_rate"]
        ui.kpi_card("Agency due date missing", f"{due.iloc[0]:.1%}" if len(due) else "–",
                    "so a benchmark is used instead", "")

    ui.section("What the quality checks found")
    d_ = dq[dq["check_name"] != "No agency due date"].sort_values("failure_rate")
    fig = go.Figure(go.Bar(
        x=d_["failure_rate"], y=d_["check_name"], orientation="h",
        marker=dict(color=ui.BLUE, cornerradius=4),
        text=d_["failure_rate"].map(lambda v: f"{v:.2%}"), textposition="outside", cliponaxis=False,
        customdata=d_[["failing_rows", "handling"]],
        hovertemplate="<b>%{y}</b><br>%{customdata[0]:,} rows (%{x:.2%})<br>Handling: %{customdata[1]}<extra></extra>",
    ))
    fig.update_xaxes(tickformat=".0%", title="Share of raw rows affected",
                     range=[0, float(d_["failure_rate"].max()) * 1.25 or 0.01])
    fig.update_yaxes(showgrid=False)
    with st.container(border=True):
        ui.show(ui.style(fig, 380, legend=False))
    table = dq.assign(failure_pct=dq["failure_rate"] * 100)
    st.dataframe(
        table[["check_name", "dimension", "failing_rows", "failure_pct", "handling"]], hide_index=True, width="stretch",
        column_config={
            "check_name": "Check", "dimension": "Dimension", "handling": "How it is handled",
            "failing_rows": st.column_config.NumberColumn("Rows affected", format="localized"),
            "failure_pct": st.column_config.NumberColumn("Share", format="%.2f%%"),
        },
    )

    ui.section("How the data flows")
    with st.container(border=True):
        st.graphviz_chart(PIPELINE_DOT, width="stretch")

    ui.section("Method")
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown(
            """
**Why not just compare response times?**
A noise complaint closes in hours; a housing repair takes weeks. An area that files many housing
complaints would look "slow" even if it were served fairly.

**The wait index**
1. For each complaint type, find the citywide median time to close.
2. For each ticket, compare its time with that median (as a ratio).
3. Average the ratios for each area, using a geometric mean so one extreme ticket cannot dominate.

`1.00` = typical. `1.30` = waits 30% longer than the city for the same problems.
A 95% confidence range is calculated for every area, and areas with fewer than 300 closed tickets are not ranked.
            """
        )
    with right, st.container(border=True):
        st.markdown(
            """
**On-time rate**
The data has a `due_date` field, but agencies fill it in on under 1% of tickets. So a ticket counts as
*on time* if it closes within the time that 75% of the same complaint type close in, citywide.

**What is left out**
* Tickets closed within 5 minutes: mostly duplicates or referrals, not real work. They still count as requests.
* Closing times before the opening time: invalid, so treated as missing.

**Caveats**
* "Closed" means the agency closed the ticket, not that the problem was fixed.
* This compares outcomes; differences can come from building age, staffing or reporting habits as well as priority.
            """
        )
