# Data dictionary

All files are UTF-8 CSV or JSON in `data/`. Times are India time (Asia/Kolkata). Money is INR.

## Raw observations — `airfare_observations.csv` (schema v2)

Append-only record of every valid flight option returned by SerpApi. Rows collected before 2026-10-18 (collector v1) were migrated once: all 16 original columns were kept exactly; new columns were added (blank where v1 did not record the value).

| Column | Meaning |
|---|---|
| observation_id | 16-hex hash of run, route, travel date, airline, flight numbers, times, stops, fare, currency |
| run_id | collection run start, `YYYYMMDDTHHMMSS` |
| collection_date, collection_time | when the run started (India time) |
| collection_timezone | `Asia/Kolkata` |
| airline | marketing airline of the first segment |
| origin, destination | IATA codes of the searched route |
| travel_date | departure date searched |
| advance_days, booking_window | n and `T+n`, n = travel_date − collection_date |
| flight_number | first segment's flight number |
| segment_flight_numbers | all segments, `|`-separated (blank for v1 rows) |
| aircraft | first segment's aircraft (may be blank) |
| departure_time, arrival_time | `YYYY-MM-DD HH:MM` local airport time |
| duration_minutes | total trip duration |
| stops | number of segments − 1 |
| layover_airports | `|`-separated (blank for v1 rows) |
| base_fare, taxes_and_fees | always blank: not provided separately by the source |
| total_fare | all-in fare shown by Google Flights |
| currency | as confirmed by the response (`INR`) |
| source | `Google Flights data accessed through SerpApi` (v1 rows: `SerpApi Google Flights`) |
| result_group | `best_flights` or `other_flights` |
| search_id | SerpApi search id (not secret) |
| collector_version, schema_version | provenance |

v1 rows include 65 options that had no price; they stay in raw and are rejected by cleaning.

## Cleaned observations — `cleaned_airfare_observations.csv`

Raw columns plus `route` (`DEL-BOM`) and `collection_timestamp`. Rebuilt from raw on every run (idempotent).

**Deduplication rule:** two rows are the same observation if they share collection date, route, travel date, flight numbers, departure and arrival time, stops, fare and currency. The earliest is kept. The same flight seen on another date, or at a different fare on the same date, is kept as a legitimate new snapshot.

## Rejected rows — `rejected_observations.csv`

Every removed row with `rejection_step` and `rejection_reason`.

## Cleaning report — `cleaning_report.json`

Row counts before/after each step, duplicates and invalid rows removed, missing values (raw and cleaned), route × window coverage, first/last collection.

## Request log — `collection_log.csv` (from collector v2)

One row per planned search: run_id, request_time, route, window, travel_date, status, http_status, attempts, flight_options, valid_observations, rejected_options (JSON of reasons), saved_observations, search_id, response_seconds, message (secrets redacted).

## Collection status — `collection_status.json`

Summary of the latest run (counts, missing combinations, duration) and `last_successful_collection`.

## Analysis — `analysis_summary.json`, `price_changes.csv`

Summary: overall fare statistics; by route, window, route × window, airline and airline within route (with a `comparable` flag, ≥ 10 observations); lead-time curve; coverage; collection runs (rows and cells per run, from stored data); request success rate (from the request log); price-change summary.

`price_changes.csv`: pairs of consecutive observations of the **same** flight on the same route and travel date from two different collection dates: earlier/later date, window, fare, change in ₹ and %.

## Index — `daily_/weekly_/monthly_airfare_price_index.csv`, `airfare_price_index.csv`

`airfare_price_index.csv` is the three files stacked (column `frequency`).

| Column | Meaning |
|---|---|
| frequency | daily, weekly, monthly |
| period | `2026-10-18`, `2026-W42` (ISO week), `2026-10` |
| period_start, period_end | dates covered |
| index_type | overall, route, advance_window, route_advance |
| route, origin, destination, advance_days, booking_window | dimensions (`ALL` = aggregated) |
| representative_fare | cell median, or geometric mean of matched cell medians |
| base_representative_fare | same cells in the base period |
| price_index | representative ÷ base × 100 (blank when not publishable) |
| change_from_base_pct, change_from_previous_pct | % changes |
| observation_count, days_with_data | evidence behind the value |
| cells_covered, cells_in_basket, coverage_ratio | coverage |
| status | ok, partial_coverage, insufficient_data, missing, no_base_data |
| base_period, aggregation, weighting, currency, methodology_version, calculated_at | metadata |

`index_metadata.json`: base date and periods, basket cells, cells without base data, thresholds, formula, disclaimer.

## DGCA / back-testing — `data/dgca/`, `backtest_report.json`, `backtest_results.csv`

See `docs/backtesting.md`. Template files list the required columns.

## Other folders

* `data/raw_responses/<run_id>/` — JSON responses for debugging (API key removed; git-ignored).
* `data/pending/` — new rows that could not be saved because the raw file was locked; merged on the next run.
* `logs/` — collector and pipeline logs (no secrets).

## Provenance columns (added 2026-10-24)

| Column | Values |
|---|---|
| data_type | `REAL_SERPAPI` (collected through SerpApi) or `SYNTHETIC_INTERPOLATED` (gap-filling estimate) |
| is_synthetic | `False` for real rows, `True` for estimates |

Synthetic rows (raw and cleaned files) have: `observation_id` starting `SYN-`, `run_id` = `SYNTHETIC`, `collection_date` = the date the estimate stands for, blank `collection_time`, blank airline/flight/time/stops/base fare/taxes, `total_fare` = the estimated representative fare, `source` = `Synthetic Interpolation — Not Live Data`, and `result_group` = the estimation method (`linear_interpolation`, `nearest_carry_forward` or `nearest_carry_backward`). All statistics in `analysis_summary.json`, the airline and price-change tables and the real index series use real rows only.

`reports/data_gap_report.csv`: one row per date × route × window from 27 Sep to 23 Oct 2026 with real_observation_count, synthetic_observation_count, estimation_method, estimated_total_fare and warning_or_status.
