"""Same Problem, Different Wait: NYC 311 service equity dashboard.

Reads only the small Parquet marts in data/marts (committed to the repo), so it
runs on Streamlit Community Cloud without the raw data or the warehouse.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Same Problem, Different Wait · NYC 311",
    page_icon=":material/location_city:",
    layout="wide",
    initial_sidebar_state="expanded",
)

import data  # noqa: E402  (set_page_config must run first)
import ui  # noqa: E402
from views import complaints, data_method, neighborhoods, operations, overview  # noqa: E402

ui.inject_css()

if not data.meta():
    st.error("No data found. Run `python run_pipeline.py` first.")
    st.stop()

pages = st.navigation(
    {
        "Explore": [
            st.Page(overview.render, title="Overview", icon=":material/dashboard:", default=True),
            st.Page(neighborhoods.render, title="Neighborhoods", icon=":material/map:", url_path="neighborhoods"),
            st.Page(complaints.render, title="Complaint types", icon=":material/category:", url_path="complaints"),
            st.Page(operations.render, title="Trends & forecast", icon=":material/trending_up:", url_path="trends"),
        ],
        "About": [
            st.Page(data_method.render, title="Data & method", icon=":material/fact_check:", url_path="method"),
        ],
    }
)

with st.sidebar:
    st.markdown('<div class="brand">NYC 311 <span>Equity</span></div>'
                '<div class="side-note">Same problem, different wait?</div>', unsafe_allow_html=True)
    st.divider()
    st.markdown("**Filters**")
    categories = [data.ALL] + sorted(
        data.load("dim_complaint_type")["complaint_category"].dropna().unique().tolist()
    )
    st.selectbox("Complaint category", categories, key="category",
                 help="Compare areas on one kind of problem, e.g. only noise complaints.")
    st.multiselect("Boroughs", ui.BOROUGHS, default=ui.BOROUGHS, key="boroughs",
                   format_func=ui.title, help="Applies to maps, tables and trend charts.")
    st.divider()
    m = data.meta()
    st.markdown(
        f'<div class="side-note">Data from <b>{m["data_from"]:%b %Y}</b> to <b>{m["data_as_of"]:%d %b %Y}</b><br>'
        f'{int(m["fact_rows"]):,} service requests<br>'
        f'Source: <a href="https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9">NYC Open Data</a><br>'
        f'Refreshed weekly by GitHub Actions</div>',
        unsafe_allow_html=True,
    )

pages.run()
