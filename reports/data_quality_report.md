# Data Quality & Cleaning Audit Report

> Generated on 2026-12-08 12:04:07 | Methodology Version 2.0

## 1. Dataset Integrity Overview
- **Raw Observations Ingested:** 21,305
- **Observations Removed:** 4,184
  - **Identical Snapshot Duplicates:** 4,119 (safely isolated)
  - **Corrupted / Invalid Records:** 65
- **Valid Cleaned Observations:** 17,121
  - **Real SerpApi Observations:** 15,621
  - **Synthetic Reference Estimates:** 1,500

## 2. 10-Step Cleaning Audit Trail
| Validation Step | Removed | Remaining | Rule Description |
| --- | --- | --- | --- |
| invalid_provenance | 0 | 21305 | data_type/source do not match (real vs synthetic) |
| missing_critical_fields | 65 | 21240 | a critical field is empty: collection_date, collection_time, airline, origin, destination, travel_date, advance_days, total_fare, currency, source (airline/collection_time: real rows only) |
| invalid_dates | 0 | 21240 | collection_date/travel_date not YYYY-MM-DD or time not HH:MM:SS |
| inconsistent_advance_days | 0 | 21240 | advance_days is not travel_date - collection_date |
| non_numeric_fare | 0 | 21240 | total_fare is not a number |
| nonpositive_fare | 0 | 21240 | total_fare is zero or negative |
| unsupported_currency | 0 | 21240 | currency not in INR (never converted) |
| invalid_airport_code | 0 | 21240 | origin/destination not a 3-letter IATA code |
| route_not_configured | 0 | 21240 | route not in config.ROUTES |
| window_not_configured | 0 | 21240 | advance_days not in config.BOOKING_WINDOWS |
| departure_date_mismatch | 0 | 21240 | departure date differs from travel_date |
| duplicate_observation_id | 0 | 21240 | same stored observation appears twice |
| same_day_snapshot_duplicate | 4119 | 17121 | same flight, travel date and fare already observed that day |
