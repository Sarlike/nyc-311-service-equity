# Same Problem, Different Wait

**Does New York City fix the same problem just as fast in every neighborhood?**
An end-to-end analytics project on 7.4 million NYC 311 service requests: automated
ingestion, a tested dbt warehouse, a mix-adjusted equity metric, cohort analysis,
neighborhood segmentation, demand forecasting, and a live dashboard.

**[▶ Live dashboard](https://nyc-311-equity.streamlit.app/)** · [One-page memo](docs/findings.md) · [Findings](#key-findings) · [How it works](#how-it-works) · [Run it yourself](#run-it-yourself)

![Map of NYC ZIP areas colored by how long residents wait compared with the city for the same complaints](docs/img/equity_map.png)

![Dashboard overview page](docs/img/app_overview.png)

---

## The question

311 is New York's line for non-emergency problems: noise, potholes, no heat,
blocked driveways. Comparing raw response times between neighborhoods is
misleading, because neighborhoods file different *kinds* of complaints: a noise
call closes in hours, a housing repair takes weeks.

So this project compares every ticket with the **citywide median for the same
complaint type**, then averages those ratios per neighborhood. The result is a
**wait index**: `1.00` is typical, `1.50` means waiting 50% longer than the rest
of the city *for the same problems*.

## Key findings

Data: 7,393,969 service requests, January 2025 to 7 December 2026.

**1. Where you live changes how long you wait, even for the same problem.**
Residents of the slowest-served 10% of ZIP areas wait **1.6× as long** as the
fastest 10%, after adjusting for complaint mix. The slowest areas are clustered
in southern Brooklyn and southwest Queens: Sheepshead Bay (ZIP 11229) waits 56%
longer than the city for the same complaints (95% CI 54–58%), Woodhaven (11421)
54% longer. Northeast Bronx (10466) waits 43% longer across 190,000 requests.

**2. The Bronx gap is a police-response gap, not a housing gap.**
Overall the Bronx waits **7% longer** than the city, and Staten Island is 23%
faster. But the Bronx is *faster* than the city on housing complaints
(0.86×). The gap comes from NYPD-handled complaints, which take **1.33× the
citywide median** for the same complaint types: residential noise (1.37×),
quality-of-life issues (1.38×) and parking (1.22×).

**3. Parking complaints split the city in two.**
Segmentation found two groups of parking-heavy areas. The 52 areas in the
slower group wait 13% longer and close **69%** of tickets on time; the 24
areas in the faster group close **80%** on time, with a similar share of
parking complaints (35–36%).

**4. Service slipped this year, in every borough.**
From September to November 2026, **73.3%** of tickets were closed on time,
down from **77.9%** in the same months of 2025 (−4.6 points). Every borough
declined, Manhattan most (−6.0 points). Adjusted for complaint mix, the same
problems took about 4% longer.

**5. Winter is the hardest season.**
January has the lowest on-time rate in both years (66–67%, vs about 78% in
early autumn). Because "on time" is judged against each complaint type's own
benchmark, this is not just a shift toward slow complaints such as heating.

**6. The biggest single gap: traffic signals in Queens.**
"Traffic Signal Condition" complaints take **6.1 h** to close in Queens vs
2.8 h citywide (2.9×), across 29,500 requests.

**7. Demand is predictable enough to plan staffing.**
A weekly demand forecast is off by **5.7%** on average across three backtests,
better than "same as last week" (6.6%) and "same week last year" (8.9%).
About 0.96M requests are expected over the next 13 weeks. Category-level
forecasts are less reliable: the model beats both baselines in 6 of 12
categories, and the dashboard says so.

## Recommendations

Written for a city operations or performance-management team:

1. **Review NYPD 311 response in the Bronx, starting with residential noise.**
   This is the largest volume-weighted gap: about 720,000 Bronx tickets handled
   at 1.33× the citywide norm. Break it down by precinct to find where the
   time is lost.
2. **Use the faster parking areas as the benchmark for the slower ones.**
   Both groups file a similar share of parking complaints, so the 11-point
   on-time gap (69% vs 80%) points to an operational difference worth
   investigating.
3. **Track the mix-adjusted on-time rate monthly, with an alert.**
   The year-over-year slip appeared in every borough and would be hidden by raw
   averages, which swing with the complaint mix. A drop of more than 2 points
   should trigger a review.
4. **Staff for winter in advance.** January is reliably the slowest month.
   The forecast gives about three months' notice of demand.
5. **Make the due date a required field.** Agencies record a due date on only
   0.4% of tickets, so there is no official SLA to hold anyone to. This
   project had to construct one.

## How it works

```mermaid
flowchart LR
    A[NYC Open Data<br/>311 API] -->|extract_311.py<br/>incremental, monthly Parquet| R[(Raw Parquet)]
    B[NYC MODZCTA<br/>boundaries + population] -->|build_geo.py| S[dbt seed]
    C[US Census ACS<br/>optional] -->|extract_census.py| R
    R --> STG[dbt staging<br/>types, cleaning, DQ flags]
    S --> STG
    STG --> INT[benchmarks per<br/>complaint type]
    INT --> F[fct_service_requests<br/>+ 4 dimensions]
    F --> M[marts: KPIs, equity,<br/>cohorts, volume]
    F --> DQ[dq_summary]
    M --> PY[Python: segmentation,<br/>forecast]
    M --> APP[Streamlit dashboard]
    PY --> APP
    GH[GitHub Actions<br/>weekly] -.->|runs everything,<br/>commits marts| APP
```

| Layer | What it does | Where |
|---|---|---|
| **Extract / load** | Pulls 311 requests from the Socrata API into one Parquet file per month. Incremental: finished months are skipped, the trailing 2 months are re-pulled because tickets keep closing after they are opened. Retries with backoff, atomic file writes. | [`pipeline/extract_311.py`](pipeline/extract_311.py) |
| **Data modeling** | dbt on DuckDB. Star schema: `fct_service_requests` with `dim_date`, `dim_agency`, `dim_complaint_type`, `dim_zip`. | [`dbt/models`](dbt/models); neighborhood names from NYC Health's UHF ZIP groupings ([seed](dbt/seeds/zip_neighborhoods.csv)) |
| **Data quality** | Bad values are flagged, never silently dropped. 31 dbt tests, including custom rate thresholds that fail the build if an upstream source breaks. A published scorecard shows what was found and how each problem was handled. | [`stg_311_requests.sql`](dbt/models/staging/stg_311_requests.sql), [`dq_summary.sql`](dbt/models/quality/dq_summary.sql) |
| **KPIs** | Median and p90 time to resolve, on-time rate, backlog, auto-closure rate, mix-adjusted wait index with 95% confidence intervals. | [`mart_kpi_monthly.sql`](dbt/models/marts/mart_kpi_monthly.sql), [`mart_zip_equity.sql`](dbt/models/marts/mart_zip_equity.sql) |
| **Cohort analysis** | Resolution curves by the month tickets were opened (like retention curves), with right-censoring handled so recent cohorts aren't understated. | [`mart_cohort_resolution.sql`](dbt/models/marts/mart_cohort_resolution.sql) |
| **Segmentation** | k-means on each area's complaint mix, requests per resident and service level; k chosen by silhouette score with a minimum segment size; segments named automatically from their distinctive features. | [`analysis/segmentation.py`](analysis/segmentation.py) |
| **Forecasting** | Weekly demand by complaint category, 13 weeks ahead: regression with annual Fourier terms, holiday flags and ARMA(1,1) errors. Rolling-origin backtest (3 origins × 13 weeks) against naive and seasonal-naive baselines. | [`analysis/forecast.py`](analysis/forecast.py) |
| **Dashboard** | Streamlit + Plotly, five pages: an overview that leads with the headline finding, a ZIP-code and neighborhood lookup and equity map, a complaint × borough heatmap, trends/cohorts/forecast, and a data-quality page. Global borough and complaint-category filters; every chart has a "how to read this" note. | [`app/`](app) |
| **Automation** | CI runs the whole pipeline on one month for every push; a weekly scheduled job refreshes the data and commits the updated marts. | [`.github/workflows`](.github/workflows) |

### Data quality: what the checks found

| Check | Rows affected | Share | How it is handled |
|---|---:|---:|---|
| No agency due date | 7,364,002 | 99.6% | Benchmark SLA used instead |
| Closed within 5 minutes (auto-closure) | 223,463 | 3.0% | Kept in volume; excluded from resolution times |
| Coordinates missing or outside NYC | 132,986 | 1.8% | Excluded from maps |
| Invalid or missing ZIP | 64,433 | 0.9% | Excluded from ZIP-level analysis |
| Missing borough | 6,684 | 0.09% | Grouped as UNKNOWN |
| Status "Closed" but no closed date | 6,040 | 0.08% | Treated as open |
| Closed before it was created | 2,616 | 0.04% | Closed date nulled |
| Duplicate request IDs | 0 | 0% | Deduplication tested anyway |

One finding changed the analysis. The dataset has a `due_date` field, which looks
like a ready-made SLA, but agencies fill it in on **under 1% of tickets**. Using
it would have produced an "on-time rate" based on a tiny, unrepresentative
slice. So the on-time KPI uses a benchmark instead: a ticket is on time if it
closes within the **citywide 75th-percentile time for its complaint type**.

### The dashboard

| Neighborhood lookup | Complaint × borough |
|---|---|
| ![ZIP scorecard](docs/img/app_neighborhoods.png) | ![Complaint heatmap](docs/img/app_complaints.png) |
| **Trends and cohorts** | **Data quality** |
| ![Trends and cohort curves](docs/img/app_trends.png) | ![Data-quality page](docs/img/app_method.png) |

### Design decisions worth noting

* **Mix adjustment.** Neighborhoods are compared on the same complaint types, using a geometric mean of per-ticket ratios, so one 900-hour outlier cannot dominate.
* **Auto-closures are excluded** from resolution times (tickets closed within 5 minutes, mostly duplicates or referrals). They stay in the volume counts.
* **Uncertainty is shown.** Every area's wait index has a 95% confidence interval, and areas with fewer than 300 closed tickets are not ranked.
* **The forecast was checked, not just fitted.** A first version with a linear trend term looked fine on one backtest but was off by 37% from another starting point. Dropping the trend and backtesting from three origins gave a stable 5.7% error.
* **Raw is immutable.** Extraction stores text exactly as the API returns it; every typing and cleaning rule lives in one dbt model, where it is visible and tested.

## Run it yourself

Requires Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run_pipeline.py           # full run: ~30-40 min the first time (download is the slow part)
streamlit run app/streamlit_app.py
```

To try it on less data, set `NYC311_START_MONTH=2026-06` before running.

Optional environment variables:

| Variable | Purpose |
|---|---|
| `NYC311_START_MONTH` | First month to load (default `2025-01`) |
| `SOCRATA_APP_TOKEN` | Free NYC Open Data app token; fewer rate-limit errors |
| `CENSUS_API_KEY` | Free key from [api.census.gov](https://api.census.gov/data/key_signup.html); adds income and poverty to the equity analysis |

The dashboard needs only the committed files in `data/marts`, so you can run it
without the pipeline.

## Limitations

* "Closed" means the agency closed the ticket, not that the problem was fixed.
* Agencies close tickets differently. The index compares like with like *within* complaint types, not agency against agency.
* MODZCTA areas approximate neighborhoods; business districts have few residents, which inflates requests per resident.
* An observational comparison: differences can reflect building age, staffing or reporting habits as well as service priority.

## Tech stack

Python · SQL · DuckDB · dbt · pandas · scikit-learn · statsmodels · Streamlit · Plotly · GitHub Actions

---

Data: [NYC Open Data: 311 Service Requests](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9) and [Modified ZCTA boundaries](https://data.cityofnewyork.us/Health/Modified-Zip-Code-Tabulation-Areas-MODZCTA-/pri4-ifjk).
