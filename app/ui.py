"""Visual system for the dashboard: palette, CSS, chart styling and small components.

Colors come from a validated, colorblind-checked palette. The categorical order
is fixed, and the wait index always uses the same diverging scale:
blue = faster than the city, gray = typical, red = slower.
"""
from __future__ import annotations

import html

import numpy as np
import plotly.graph_objects as go
import streamlit as st

# ---- Palette -------------------------------------------------------------------
INK, INK_2, MUTED = "#191919", "#555555", "#8a8a8a"
GRID, AXIS, PAGE, CARD = "#ececec", "#c2c2c2", "#f6f7f9", "#ffffff"
NAVY, BLUE, BLUE_DARK = "#0e3d7e", "#257de0", "#1757ac"
GOOD_TEXT, BAD_TEXT = "#006c10", "#b42324"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BOROUGHS = ["BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND"]
BOROUGH_COLORS = dict(zip(BOROUGHS, SERIES))
DIVERGING = [
    [0.00, "#0f4a96"], [0.20, "#338ced"], [0.40, "#b6d5f8"],
    [0.50, "#ededed"],
    [0.60, "#f6c0c0"], [0.80, "#ec4647"], [1.00, "#a51d1e"],
]
SEQUENTIAL = ["#e3effd", "#b6d5f8", "#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"]
# The wait-index color scale saturates at 1.6x either way: most areas sit within
# that range, so a 2x limit would leave the real differences looking pale.
WAIT_MAX = 1.6
WAIT_CLIP = float(np.log2(WAIT_MAX))
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'


def diverging_color(index: float) -> str:
    """Hex color for a wait index on the shared diverging scale (clipped at 2x)."""
    x = float(np.clip(np.log2(index), -WAIT_CLIP, WAIT_CLIP)) / (2 * WAIT_CLIP) + 0.5
    for (x0, c0), (x1, c1) in zip(DIVERGING, DIVERGING[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            a = np.array([int(c0[i:i + 2], 16) for i in (1, 3, 5)])
            b = np.array([int(c1[i:i + 2], 16) for i in (1, 3, 5)])
            r, g, bl = (a + (b - a) * t).round().astype(int)
            return f"#{r:02x}{g:02x}{bl:02x}"
    return DIVERGING[-1][1]


def direction_color(index: float) -> str:
    """Solid color for bar charts: blue = faster, gray = typical (within 3%), red = slower."""
    if abs(index - 1) < 0.03:
        return "#b4b4b4"
    return "#ec4647" if index > 1 else "#257de0"


# ---- Plain-English formatting ---------------------------------------------------
def wait_phrase(index: float, short: bool = False) -> str:
    """1.31 -> '31% longer'; 0.8 -> '20% faster'; ~1 -> 'about the same'."""
    if index is None or np.isnan(index):
        return "not enough data"
    pct = abs(index - 1)
    if pct < 0.03:
        return "typical" if short else "about the same as the city"
    if index >= 2:
        return f"{index:.1f}× as long"
    if index <= 0.5:
        return f"{1 / index:.1f}× faster"
    word = "longer" if index > 1 else "faster"
    return f"{pct:.0%} {word}"


def hours_phrase(h: float) -> str:
    if h is None or np.isnan(h):
        return "–"
    if h < 1:
        return f"{h * 60:.0f} min"
    if h < 10:
        return f"{h:.1f} h"
    if h < 48:
        return f"{h:.0f} h"
    return f"{h / 24:.0f} days"


def title(b: str) -> str:
    return b.title() if isinstance(b, str) else b


# ---- CSS -----------------------------------------------------------------------
CSS = f"""
<style>
  .stApp {{ background: {PAGE}; }}
  .block-container {{ padding-top: 1.6rem; padding-bottom: 4rem; max-width: 1280px; }}
  h1, h2, h3 {{ letter-spacing: -0.015em; color: {INK}; }}
  [data-testid="stSidebar"] {{ background: #ffffff; border-right: 1px solid {GRID}; }}
  [data-testid="stSidebarNav"] a span {{ font-size: 0.95rem; }}

  /* Bordered containers become cards */
  [data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{
      background: {CARD}; border-radius: 14px !important; border-color: {GRID} !important;
      box-shadow: 0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06);
  }}

  .hero {{
      margin-top: .6rem;
      background: linear-gradient(120deg, {NAVY} 0%, {BLUE_DARK} 55%, {BLUE} 100%);
      color: #fff; border-radius: 18px; padding: 2.1rem 2.4rem 1.9rem; margin-bottom: 1.4rem;
      box-shadow: 0 10px 30px rgba(14,61,126,.18);
  }}
  .hero .eyebrow {{ text-transform: uppercase; letter-spacing: .12em; font-size: .75rem; opacity: .8; font-weight: 600; }}
  .hero h1 {{ color: #fff; font-size: 2.15rem; line-height: 1.2; margin: .45rem 0 .7rem; max-width: 46rem; padding: 0; }}
  .hero p {{ font-size: 1.02rem; opacity: .92; max-width: 46rem; margin: 0; line-height: 1.55; }}
  .hero .pills {{ margin-top: 1.1rem; display: flex; gap: .5rem; flex-wrap: wrap; }}
  .hero .pill {{ background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.22);
                padding: .28rem .75rem; border-radius: 999px; font-size: .82rem; }}

  .page-head .eyebrow {{ text-transform: uppercase; letter-spacing: .12em; font-size: .72rem;
                         color: {BLUE}; font-weight: 700; }}
  .page-head h1 {{ font-size: 1.9rem; margin: .2rem 0 .35rem; padding: 0; }}
  .page-head p {{ color: {INK_2}; font-size: 1rem; max-width: 50rem; margin: 0 0 1.2rem; }}

  .section {{ margin: 1.8rem 0 .6rem; }}
  .section h3 {{ font-size: 1.25rem; margin: 0; padding: 0; }}
  .section p {{ color: {INK_2}; margin: .2rem 0 0; font-size: .93rem; }}

  .kpi-label {{ color: {INK_2}; font-size: .82rem; font-weight: 600; letter-spacing: .01em; }}
  .kpi-value {{ font-size: 2rem; font-weight: 700; color: {INK}; line-height: 1.15; margin-top: .15rem; }}
  .kpi-sub {{ color: {MUTED}; font-size: .8rem; margin-top: .1rem; min-height: 2.5rem; }}
  .chip {{ display: inline-block; padding: .1rem .5rem; border-radius: 999px; font-size: .76rem; font-weight: 600; }}
  .chip.good {{ background: #e6f4e8; color: {GOOD_TEXT}; }}
  .chip.bad  {{ background: #fdeaea; color: {BAD_TEXT}; }}
  .chip.flat {{ background: #efefef; color: {INK_2}; }}

  .howto {{ background: #eef5fe; border: 1px solid #d3e5fb; border-radius: 10px; padding: .6rem .85rem;
            color: #1f3b63; font-size: .86rem; margin: .2rem 0 .8rem; }}
  .howto b {{ color: {NAVY}; }}
  .legend-dot {{ display:inline-block; width:.7rem; height:.7rem; border-radius:3px; margin:0 .25rem -.05rem .5rem; }}

  .insight .tag {{ font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: {BLUE}; }}
  .insight .big {{ font-size: 1.6rem; font-weight: 700; color: {INK}; margin: .25rem 0 .2rem; }}
  .insight .txt {{ color: {INK_2}; font-size: .92rem; line-height: 1.45; }}
  .insight {{ min-height: 9.6rem; }}
  .kpi-spacer {{ height: 58px; display: flex; align-items: flex-end; color: {MUTED}; font-size: .78rem; }}

  .score-big {{ font-size: 2.4rem; font-weight: 800; line-height: 1.1; }}
  .muted {{ color: {MUTED}; font-size: .85rem; }}
  .brand {{ font-weight: 800; font-size: 1.15rem; color: {INK}; letter-spacing: -.01em; }}
  .brand span {{ color: {BLUE}; }}
  .side-note {{ color: {MUTED}; font-size: .8rem; line-height: 1.45; }}
  [data-testid="stMetric"] {{ background: transparent; }}
  .stTabs [data-baseweb="tab-list"] {{ gap: .25rem; }}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


# ---- Components -----------------------------------------------------------------
def hero(eyebrow: str, headline: str, body: str, pills: list[str]) -> None:
    pills_html = "".join(f'<span class="pill">{html.escape(p)}</span>' for p in pills)
    st.markdown(
        f'<div class="hero"><div class="eyebrow">{html.escape(eyebrow)}</div>'
        f"<h1>{headline}</h1><p>{body}</p><div class=\"pills\">{pills_html}</div></div>",
        unsafe_allow_html=True,
    )


def page_header(eyebrow: str, heading: str, body: str) -> None:
    st.markdown(
        f'<div class="page-head"><div class="eyebrow">{html.escape(eyebrow)}</div>'
        f"<h1>{html.escape(heading)}</h1><p>{body}</p></div>",
        unsafe_allow_html=True,
    )


def section(heading: str, body: str = "") -> None:
    st.markdown(f'<div class="section"><h3>{html.escape(heading)}</h3>'
                f'{f"<p>{body}</p>" if body else ""}</div>', unsafe_allow_html=True)


def how_to_read(text: str) -> None:
    st.markdown(f'<div class="howto"><b>How to read this:</b> {text}</div>', unsafe_allow_html=True)


def wait_legend() -> str:
    return (f'<span class="legend-dot" style="background:#257de0"></span>faster than the city'
            f'<span class="legend-dot" style="background:#b4b4b4"></span>typical'
            f'<span class="legend-dot" style="background:#ec4647"></span>slower')


def delta_chip(change: float | None, higher_is_better: bool, fmt: str = "{:+.0%}") -> str:
    if change is None or np.isnan(change):
        return ""
    if abs(change) < (0.05 if "pts" in fmt else 0.005):
        cls, arrow = "flat", "→"
    else:
        good = (change > 0) == higher_is_better
        cls, arrow = ("good" if good else "bad"), ("▲" if change > 0 else "▼")
    return f'<span class="chip {cls}">{arrow} {fmt.format(change)} vs last year</span>'


def kpi_card(label: str, value: str, sub: str, chip: str, spark_x=None, spark_y=None, spark_color=BLUE) -> None:
    with st.container(border=True):
        st.markdown(
            f'<div class="kpi-label">{html.escape(label)}</div>'
            f'<div class="kpi-value">{value}</div>'
            f'<div class="kpi-sub">{chip} {html.escape(sub)}</div>',
            unsafe_allow_html=True,
        )
        if spark_y is None or len(spark_y) <= 1:
            st.markdown('<div class="kpi-spacer"></div>', unsafe_allow_html=True)
        else:
            fig = go.Figure(go.Scatter(
                x=spark_x, y=spark_y, mode="lines", line=dict(color=spark_color, width=2),
                fill="tozeroy", fillcolor="rgba(37,125,224,0.08)", hoverinfo="skip",
            ))
            lo, hi = float(np.nanmin(spark_y)), float(np.nanmax(spark_y))
            pad = (hi - lo) * 0.15 or abs(hi) * 0.05 or 1
            fig.update_layout(height=58, margin=dict(l=0, r=0, t=6, b=0), showlegend=False,
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            fig.update_xaxes(visible=False)
            fig.update_yaxes(visible=False, range=[lo - pad, hi + pad])
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "staticPlot": True})


def insight_card(tag: str, big: str, text: str) -> None:
    with st.container(border=True):
        st.markdown(f'<div class="insight"><div class="tag">{html.escape(tag)}</div>'
                    f'<div class="big">{big}</div><div class="txt">{text}</div></div>',
                    unsafe_allow_html=True)


# ---- Chart styling --------------------------------------------------------------
PLOT_CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}


def style(fig: go.Figure, height: int = 420, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        font=dict(family=FONT, color=INK, size=13),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=8, t=36 if legend else 12, b=8),
        hoverlabel=dict(bgcolor="white", bordercolor=GRID, font=dict(family=FONT, color=INK, size=13)),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0, title=None, font=dict(color=INK_2)),
        showlegend=legend,
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=AXIS, tickfont=dict(color=INK_2), title_font=dict(color=INK_2, size=12))
    fig.update_yaxes(gridcolor=GRID, linecolor=AXIS, tickfont=dict(color=INK_2), title_font=dict(color=INK_2, size=12),
                     zeroline=False)
    return fig


def ratio_axis(fig: go.Figure, values, axis: str = "x", title: str = "") -> None:
    """Log2 axis for wait indexes, labelled in plain words, symmetric around 'typical'.
    Leaves extra room so outside bar labels are not clipped."""
    reach = float(np.nanmax(np.abs(np.log2(values))))
    lim = max(1.0, reach * 1.25 + 1.0)
    step = 4 if reach > 1.5 else 2          # three ticks only: faster, typical, slower
    ticks = [1 / step, 1, step]
    text = [("Typical" if t == 1 else f"{1 / t:g}× faster" if t < 1 else f"{t:g}× slower") for t in ticks]
    upd = dict(range=[-lim, lim], tickvals=np.log2(ticks).tolist(), ticktext=text, title=title, tickangle=0)
    (fig.update_xaxes if axis == "x" else fig.update_yaxes)(**upd)


def show(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)


def wait_colorbar() -> dict:
    ticks = [1 / WAIT_MAX, 1 / 1.25, 1, 1.25, WAIT_MAX]
    return dict(
        title=dict(text="", side="top"), thickness=12, len=0.75, outlinewidth=0,
        tickvals=np.log2(ticks).tolist(),
        ticktext=[f"{WAIT_MAX}× faster", "1.25× faster", "Typical", "1.25× slower", f"{WAIT_MAX}× slower+"],
        tickfont=dict(color=INK_2, size=11),
    )
