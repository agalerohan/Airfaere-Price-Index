# Prototype Airfare Price Index — methodology v2.0

The index measures how the typical advertised one-way economy fare for a fixed set of route × booking-window combinations changes relative to a base period. It is an **unweighted academic prototype**, not an official CPI component.

## 1. Fare measure

`total_fare` in INR as returned by Google Flights via SerpApi (all-in price shown for one adult). Base fare and taxes are not provided separately and are never estimated. Fares in any other currency are rejected, never converted.

## 2. Levels (kept distinct)

| Level | Definition | Where |
|---|---|---|
| Individual flight fare | one cleaned observation | cleaned CSV, observation table |
| Cell representative fare | **median** fare of one route × window (e.g. DEL-BOM T+7) in a period | `route_advance` rows |
| Route / window / overall representative fare | **geometric mean** of the cell medians in that group | `route`, `advance_window`, `overall` rows |
| Daily / weekly / monthly index | the formula below at each frequency | three index files |
| Descriptive statistics (mean, min, max…) | over all collection dates, not an index | `analysis_summary.json` |

## 3. Formula

```
Index = Current Representative Fare / Base Representative Fare × 100
```

Example: base ₹5,000, current ₹6,000 → index 120, i.e. 20 % above the base period, provided the cells compared are the same.

### Cell (route × window)

* **Daily:** median of that day's deduplicated observations. Needs at least `MIN_OBSERVATIONS_PER_CELL` (3) observations, otherwise the cell is treated as missing.
* **Weekly:** median of the cell's daily medians in the ISO week (Monday–Sunday), so each collection day counts once.
* **Monthly:** median of the cell's daily medians in the calendar month.
* Cell index = cell representative fare ÷ cell base representative fare × 100.

### Aggregates (route, booking window, overall)

Unweighted geometric mean (Jevons) of the cell relatives over the matched basket cells present in the period:

```
I = 100 × exp( mean( ln(P_c,t / P_c,0) ) )   over cells c present in period t
  = 100 × GM(P_c,t) / GM(P_c,0)
```

So the simple formula holds with representative fare = geometric mean of the matched cell medians. The geometric mean is the standard elementary aggregate in CPI practice (ILO/IMF CPI Manual): it does not let expensive routes dominate and is not affected by the order of comparison.

**Why medians:** fares are skewed (₹4,473 to ₹50,821 in the stored data against a median of ₹8,875; a few non-stop and long one-stop itineraries are 4–6× the typical fare). The median is not pulled by these few results, and individual itineraries are never dropped as "outliers" by hand.

## 4. Base period and basket

* `BASE_DATE = "2026-10-18"` in `config.py` (the earliest date with all 25 cells collected, including T+45). Weekly base = ISO week 2026-W42; monthly base = October 2026. Each frequency's base period equals 100.
* Set `BASE_DATE = None` to automatically select the earliest collection date with full basket coverage.
* **Fixed basket** = all 25 configured cells: 5 routes × 5 booking windows (T+1, T+7, T+15, T+30, T+45) are fully present in the basket.
* Prior dates (2026-09-27 to 2026-10-17) collected 20 cells (80% coverage $\ge$ 75% threshold) and are reported with status `partial_coverage` for the overall index. Dates from 2026-10-18 onwards have 100% coverage with status `ok`.

## 5. Coverage and insufficient data

| Status | Meaning |
|---|---|
| `ok` | all basket cells of the aggregate present |
| `partial_coverage` | ≥ 75 % (`MIN_BASKET_COVERAGE`) present; index computed on the matched cells only and flagged |
| `insufficient_data` | below 75 %; no index value is published |
| `missing` | a basket cell has no data in that period |
| `no_base_data` | cell outside the basket |

No percentage change is calculated from a missing or zero value. `change_from_previous_pct` is computed only between consecutive periods of the same series that both have a value.

## 6. Weighting

No route weights are used: no credible, current weight set is configured in the project. The index is labelled `weighting = unweighted`. If an official DGCA passenger-traffic file is supplied (`docs/backtesting.md`), `analysis/backtest.py` produces a **separate** traffic-weighted prototype (`data/weighted_prototype_index.csv`) using passenger shares as weights on the route indexes. The published index stays unweighted.

## 7. Interpretation and caveats

* Daily values exist only for dates when a collection ran (currently 8 dates). Gaps are not filled.
* Within a window the travel date moves with the collection date (fixed lead time, as in CPI airfare practice), so the index mixes in day-of-week and seasonal effects of the travel date.
* Google Flights results are searched prices, not transaction prices or tickets sold.
* Five routes are a small sample of the Indian domestic market.

## 8. Output fields

Each index row stores: frequency, period, period start/end, index type, route, window, representative fare, base representative fare, index, change from base and from previous period, observation count, days with data, cells covered / in basket, coverage ratio, status, base period, aggregation, weighting, currency, methodology version and calculation time. See `docs/data_dictionary.md`.

## 9. Results on the stored data (calculated 2026-10-18)

| Frequency | Periods | Overall index |
|---|---|---|
| Daily | 27 Sep, 4, 5, 6, 10, 16, 17, 18 Oct | 100.00, 102.27, 93.86, 99.30, 104.47, 107.74, 103.20, 100.08 |
| Weekly | W39–W42 | 100.00, 102.27, 95.71, 102.72 |
| Monthly | Sep, Oct 2026 | 100.00, 96.63 |

September has a single collection date, so the monthly base is thin. All periods have complete basket coverage.

## 10. Changes from methodology v1

v1 used the mean fare of a whole collection run, required ≥ 600 rows per run (which silently excluded every run after 6 Oct 2026, when Google Flights started returning fewer itineraries), and counted SerpApi's cached duplicate runs as separate observations. v2 uses cell medians, explicit coverage rules and deduplicated data.

## 11. Real-only index and synthetic reference series (added 2026-10-24)

Real collections did not happen every day (12 of the 27 days from 27 Sep to 23 Oct 2026). To draw a continuous line, `analysis/fill_missing_dates.py` adds **synthetic estimates**. They are not airfare observations and never come from SerpApi.

* Every index file now has a `series` column:
  * `real`: calculated from real SerpApi observations only, exactly as before. Dates without a collection have no value. This is the default everywhere (dashboard, API, back-test, weights).
  * `reference`: the same method, but missing route × window cells use the synthetic estimate. Labelled "Continuous reference index including synthetic interpolated estimates (not live data)".
* Each row also stores `synthetic_observation_count`, `synthetic_days` and `synthetic_share` (share of cell-days that are estimates). In the real series these are always 0.
* The base period, basket, median and geometric-mean method are unchanged. On real collection dates both series are identical.

**How an estimate is made** (per route × window): the reference points are the real daily medians on dates with at least 3 real observations. A missing date between two reference dates gets their straight-line interpolation. Before the first or after the last reference date, the nearest median is carried for at most 3 days (`SYNTHETIC_MAX_NEAREST_DAYS`). Anything further stays missing and is listed as a warning in `reports/data_gap_report.csv`. No random variation is added. A date with any real observation for the cell is never filled, and an estimate is removed automatically when a real collection later covers its date.

Synthetic values must not be read as evidence that actual fares rose or fell on those dates. They only bridge the gaps between real collections.

**Update 2026-10-24:** the fill now runs daily from **20 Sep 2026 to today**, with no day limit on carrying the nearest real value (`SYNTHETIC_MAX_NEAREST_DAYS = None`), so no day is left empty in the reference series. 20–26 Sep is *before* the first real collection (27 Sep). Those days are **pre-collection estimates**: a flat copy of the 27 Sep values. They are tagged `pre_collection_carry_backward` and shown on the dashboard. The base date is the verified complete collection date `2026-10-18` (all 25 cells present, index = 100.00); synthetic estimates never enter the base period. T+45 is fully incorporated into the 25-cell basket on and after 18 Oct.
