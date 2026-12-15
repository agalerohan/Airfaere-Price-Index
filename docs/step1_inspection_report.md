# STEP 1–3: Inspection report and phase plan (2026-10-18)

Inspected before any edit. A verified copy of every source file and all three CSVs
(SHA-256 checksums) is in `backups/2026-10-18_pre_upgrade/`.

## 1. What exists

| Area | File | Current behaviour |
|---|---|---|
| Collector | `collectors/serpapi_collector.py` | SerpApi `google_flights`, one-way economy, INR, 5 routes × T+1/7/15/30. One request each, 60 s timeout, no retry. Appends rows to the raw CSV. Raises at import if the key is missing. |
| Probe script | `test_serpapi.py` | Makes a **live** SerpApi call at import time and overwrites `serpapi_del_bom_response.json`. Any test runner that collects `test_*.py` would spend quota. |
| Cleaning | `analysis/clean_data.py` | Numeric coercion, drops missing critical fields, fare ≤ 0, unknown windows/routes, exact duplicate rows. Writes the cleaned CSV directly (no atomic write). |
| Index | `analysis/calculate_index.py` | "Cycle" = one collection timestamp with ≥ 600 rows. Base = first such cycle. Index = **mean** fare / base mean × 100 for overall, route, window and route×window. |
| Analysis | `analysis/analyze_data.py` | Console-only descriptive statistics on the raw CSV; runs at import. |
| Pipeline | `update_project.py` | collector → clean → index via subprocess. Stops on failure but always exits 0. |
| Dashboard | `app.py`, `templates/index.html`, `static/js/dashboard.js`, `static/css/style.css` | Flask + Bootstrap 5 + Chart.js. Endpoints: summary, index-trend, route-index, advance-index, route-advance-index, airline-summary, fare-stats, price-change, observations, filters. Never loads `.env`. |
| Config | `.env` (`SERPAPI_API_KEY`, plus an unused `DUFFEL_API_KEY`), `.gitignore` (covers `.env`) | No `.env.example`. Routes/windows hardcoded in 4 files. |
| Env | `.venv` Python 3.13.7 | Flask 3.1, pandas 3.0, requests, python-dotenv. No pytest. |
| Git | – | Folder is **not** a git repository. |

## 2. Data as stored

Raw `data/airfare_observations.csv`: 8,678 rows, 16 columns
(`collection_date, collection_time, airline, origin, destination, travel_date, advance_days,
flight_number, aircraft, departure_time, arrival_time, duration_minutes, stops, total_fare,
currency, source`). 16 collection runs, 2026-09-27 → 2026-10-18, all INR, all
"SerpApi Google Flights". `advance_days` always equals travel_date − collection_date.
65 rows have no fare, 40 have no aircraft. No T+45 data exists yet.

Cleaned CSV: 8,613 rows. Index CSV: 270 rows, last index point 2026-10-06.

## 3. Bugs and risks found

1. **Index silently stopped on 2026-10-06.** Runs since 2026-10-10 return ~400–455 flights
   (all 20 route/window cells still covered), below the hardcoded 600-row threshold, so
   five newer runs are excluded without warning.
2. **Duplicate snapshots inflate data.** Runs minutes apart (27 Sep ×4, 6 Oct ×3, 18 Oct ×2)
   are byte-identical (SerpApi returns cached results). 4,148 raw rows repeat an
   earlier same-day observation of the same flight at the same fare.
3. Mean fare is used for the index; fares range ₹4,473–₹50,821 with long-haul
   connection outliers, so a median is more robust.
4. Raw file is appended with no validation; currency is hardcoded "INR" instead of
   taken from the response; API errors inside a 200 response (`"error"` key) are
   treated as successful empty collections.
5. Non-atomic CSV writes: an Excel lock mid-write could leave a truncated file.
6. Pipeline exit code is always 0; `test_serpapi.py` would spend quota under pytest.
7. Hardcoded route/window lists in collector, cleaner, index and app (T+45 missing).

## 4. Phase plan

| Phase | Change | Data risk |
|---|---|---|
| 1 | `config.py` (routes, windows incl. T+45, base period, SerpApi settings), secure key loading, `.env.example`; robust collector with retries, validation, request log, raw responses | Raw CSV gets new columns (`observation_id`, `booking_window`, `run_id`, …). **One-time migration that rewrites the raw file**, keeping every original row and value; verified row-by-row against the backup. |
| 2 | `storage.py` atomic CSV/JSON writes; new cleaner with step counts, documented dedup rule, JSON cleaning report | Cleaned CSV is a derived file, rebuilt from raw. |
| 3–4 | Analysis module + index v2: daily cells, median representative fare, Jevons (geometric mean) aggregation over a fixed basket, coverage flags, daily/weekly/monthly | Index CSV schema changes; dashboard/API updated together. |
| 5 | Pipeline with stages, exit codes, `--skip-collection`, `--dry-run` | none |
| 6–7 | Dashboard + API extended to the new outputs | none |
| 8 | DGCA import + back-testing framework; marked pending unless real reference data is supplied | none |
| 9–10 | unittest suite (stdlib, no extra install), optional live test behind an env flag, docs | none |
