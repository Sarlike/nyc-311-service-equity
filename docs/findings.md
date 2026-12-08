# Memo: Same problem, different wait

**To:** NYC service operations / performance management
**Re:** Where 311 response is unequal, and what to do about it
**Data:** 7,393,969 NYC 311 service requests, January 2025 to 7 December 2026 ([NYC Open Data](https://data.cityofnewyork.us/Social-Services/311-Service-Requests-from-2010-to-Present/erm2-nwe9))

---

## Bottom line

Neighborhoods wait different amounts of time for the **same** problems. After
adjusting for complaint mix, the slowest-served 10% of ZIP areas wait **1.6× as
long** as the fastest 10%. Most of the gap comes from a few places and one kind of
work, so it can be targeted. Service also got worse this year in every borough.

## What we found

| # | Finding | Evidence |
|---|---|---|
| 1 | **The slowest areas are in southern Brooklyn and southwest Queens.** | Sheepshead Bay (ZIP 11229) waits **56% longer** than the city for the same complaints (95% CI 54–58%), Woodhaven (11421) 54% longer. Northeast Bronx (10466) waits 43% longer across 190,000 requests, the largest volume of any slow area. |
| 2 | **The Bronx gap is a police-response gap, not a housing gap.** | The Bronx waits 7% longer than the city overall, but it is *faster* on housing (0.86×). NYPD-handled complaints there run at **1.33×** the city norm across about 720,000 tickets: residential noise 1.37×, quality of life 1.38×, parking 1.22×. |
| 3 | **Parking-heavy areas split into two service levels.** | Two clusters file the same share of parking complaints (35–36%). The 52 areas in the slower cluster close **69%** of tickets on time and the 24 in the faster one close **80%**. |
| 4 | **Service slipped year over year, in every borough.** | On-time rate for September–November fell from **77.9%** (2025) to **73.3%** (2026). Manhattan fell the most (−6.0 points). |
| 5 | **January is the worst month, every year.** | The on-time rate is 66–67% in January vs about 78% in early autumn. The rate is judged against each complaint type's own benchmark, so the drop isn't just more heating complaints. |
| 6 | **Biggest single gap: traffic signals in Queens.** | Traffic Signal Condition complaints take 6.1 h to close in Queens vs 2.8 h citywide (2.9×), across 29,500 requests. |

## Recommendations

1. **Start with NYPD noise response in the Bronx.** This is the largest
   volume-weighted gap. Break it down by precinct and shift to find where the time
   is lost.
2. **Pair each slow parking area with a fast one.** The two clusters have the same
   complaint mix, so an 11-point on-time gap points to process, not demand. Compare
   how enforcement is dispatched and how tickets are closed in each.
3. **Report a mix-adjusted on-time rate every month, with an alert.** Raw averages
   swing with the complaint mix and hid this year's decline. A drop of more than 2
   points should trigger a review.
4. **Plan winter staffing in October.** The demand forecast is off by 5.7% on
   average (backtested from three starting points) and gives about a quarter's
   notice.
5. **Make the due date a required field.** Agencies fill it in on 0.4% of
   tickets, so there is no official service level to measure against.

## How to read these numbers

* **Wait index.** Each ticket's time to close is divided by the citywide median for
  its complaint type, and these ratios are averaged per area (geometric mean). A
  value of 1.00 is typical and 1.50 means 50% longer *for the same problems*.
* **On time** means closed within the citywide 75th-percentile time for that
  complaint type. This benchmark is used because the official due date is almost
  always blank.
* **Caveats.** "Closed" means the agency closed the ticket, not that the problem
  was fixed. This is an observational comparison: building age, staffing and
  reporting habits can matter as well as priority. Areas with fewer than 300 closed
  tickets aren't ranked, and every area's estimate has a 95% confidence interval.
* **Neighborhoods** are NYC Health's United Hospital Fund (UHF) groupings of ZIP
  codes.

Full method, code and tests: [README](../README.md) · Interactive dashboard: see the README.
