# API documentation

Base URL when running locally: `http://127.0.0.1:5000`. All endpoints are `GET`, read-only, and serve the files produced by `update_project.py`. They never call SerpApi and never expose environment variables or keys. No official agency (NSO, RBI, MoSPI, DGCA) is connected to this API.

## Response schema

Success:

```json
{ "data": <object or list>,
  "meta": { "currency": "INR", "source": "Google Flights data accessed through SerpApi", "data_mode": "stored", "...": "endpoint specific" } }
```

Error (400 bad parameter, 404 unknown endpoint, 503 data file missing/unreadable, 500 unexpected):

```json
{ "error": { "message": "Unknown route 'DEL-XXX'. Use one of: BLR-HYD, BOM-BLR, DEL-BLR, DEL-BOM, DEL-CCU.", "status": 400 } }
```

Missing numeric values are `null`, never 0. Responses carry `Cache-Control: no-store`.

## Common query parameters

| Parameter | Values | Default |
|---|---|---|
| `frequency` | `daily`, `weekly`, `monthly` | `daily` |
| `route` | `DEL-BOM`, `DEL-BLR`, `BOM-BLR`, `DEL-CCU`, `BLR-HYD`, `ALL` | `ALL` |
| `advance` (or `window`) | `1`, `7`, `15`, `30`, `45` (also `T+7`), `ALL` | `ALL` |
| `start`, `end` | `YYYY-MM-DD`, filters index periods | none |
| `page`, `page_size` | integers ≥ 1; `page_size` ≤ 200 | 1, 25 |

Invalid values return 400 with an explanation.

## Endpoints

| Endpoint | Purpose | Parameters |
|---|---|---|
| `/api/summary` | overview cards: latest overall daily index, base index/period, representative fares, raw/cleaned counts, routes, last successful collection, latest collection status, disclaimer | – |
| `/api/index-trend` | index series for the selection (overall / route / window / route × window chosen automatically from the filters) | frequency, route, advance, start, end |
| `/api/index/daily`, `/api/index/weekly`, `/api/index/monthly` | same as index-trend for a fixed frequency | route, advance, start, end |
| `/api/route-index` | latest period: each route's index (or route × window if `advance` given) | frequency, advance |
| `/api/advance-index` | latest period: each booking window (all five listed; T+45 `null` until base data exists) | frequency, route |
| `/api/route-advance-index` | latest period matrix for the heatmap: index, median fare, observations per cell | frequency |
| `/api/lead-time` | median fare by booking window over all collection dates | route |
| `/api/route-summary` | fare statistics by route and route × window | – |
| `/api/airline-summary` | airline statistics; within one route if `route` given (like-for-like), `comparable` flag (≥ 10 obs.) | route |
| `/api/price-changes` | matched same-flight fare changes: summary + largest changes | route, limit (≤ 200) |
| `/api/observations` | cleaned observations, newest first, paginated | route, advance, airline, q (search), date_from, date_to, page, page_size |
| `/api/observations.csv` | same filters, CSV download (all matching rows) | as above |
| `/api/data-quality` | cleaning steps and counts, missing values, coverage, collection runs | – |
| `/api/collection-status` | latest run summary, last successful collection, request log statistics, last 50 requests | – |
| `/api/methodology` | formula, base periods, basket, thresholds, limitations, DGCA status | – |
| `/api/backtest` | DGCA route-selection and back-testing report (`pending` until data supplied) | – |
| `/api/filters` | routes, windows, airlines, collection dates for drop-downs | – |

## Examples (real responses from the stored data, shortened)

`GET /api/summary`

```json
{"data": {"latest_index": 100.08, "latest_period": "2026-10-18", "latest_status": "ok",
          "latest_representative_fare": 8912.19, "base_index": 100, "base_period": "2026-09-27",
          "base_representative_fare": 8905.36, "raw_observations": 8678, "cleaned_observations": 4494,
          "routes": 5, "last_successful_collection": "2026-10-18 16:47:27", "...": "..."},
 "meta": {"note": "Values come from stored CSV files produced by the pipeline; they are not live prices.",
          "currency": "INR", "source": "Google Flights data accessed through SerpApi", "data_mode": "stored"}}
```

`GET /api/index/weekly?route=DEL-BOM`

```json
{"data": [{"period": "2026-W39", "period_start": "2026-09-21", "period_end": "2026-09-27",
           "price_index": 100.0, "representative_fare": 8390.69, "base_representative_fare": 8390.69,
           "change_from_base_pct": 0.0, "change_from_previous_pct": null, "observation_count": 229,
           "cells_covered": 4, "cells_in_basket": 4, "coverage_ratio": 1.0, "status": "ok"}, "..."],
 "meta": {"frequency": "weekly", "index_type": "route", "route": "DEL-BOM", "booking_window": "ALL",
          "base_period": "2026-W39", "base_index": 100, "message": null, "currency": "INR", "...": "..."}}
```

`GET /api/observations?page_size=1`

```json
{"data": [{"observation_id": "152668ff814a6618", "collection_date": "2026-10-18", "collection_time": "16:36:33",
           "route": "BLR-HYD", "airline": "IndiGo", "flight_number": "6E 6876", "travel_date": "2026-10-19",
           "advance_days": 1, "booking_window": "T+1", "stops": 1, "total_fare": 5474, "currency": "INR", "...": "..."}],
 "meta": {"page": 1, "page_size": 1, "pages": 4494, "total": 4494, "message": null, "...": "..."}}
```

## Consistency

The API reads the same CSV/JSON files the pipeline writes; the dashboard uses only these endpoints. Tests (`tests/test_app.py`) check that `/api/summary` matches `daily_airfare_price_index.csv` and that no response contains the API key.
