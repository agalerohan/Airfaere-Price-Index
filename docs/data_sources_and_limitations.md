# Data Sources and Limitations

## 1. Live Airfare Source

**Google Flights data accessed through SerpApi** (`engine=google_flights`) is the only live fare source.

* **Search Parameters:** One-way (`type=2`), economy cabin (`travel_class=1`), 1 adult passenger, `currency=INR`, language English (`hl=en`), geographic market `gl=us`.
  * *Point-of-Sale Note:* `gl=us` is SerpApi's standard default parameter and was consistently utilized for all historical observations collected since project inception. It is kept explicit to guarantee market consistency. Changing to `gl=in` would introduce point-of-sale pricing shifts that would break historical comparability across time.
* **Direct Scraping Policy:** The project strictly avoids unauthorized HTML scraping of airline or OTA websites, and does not use Duffel, Amadeus, Kiwi, Skyscanner, or any secondary live API providers.
* **API Caching & Redundant Quota Protection:** SerpApi caches identical flight queries for approximately one hour; repeat queries within that window return cached JSON without billing additional credits. The pipeline's duplicate-detection filter isolates same-day identical snapshots into `data/rejected_observations.csv`.
* **Quota Management:** A complete collection sweep across 5 routes × 5 booking windows executes 25 API requests per day. The collector verifies remaining search quota via SerpApi's free Account API before initiating requests, preventing quota exhaustion errors.

## 2. Official Civil Aviation Reference Data (DGCA)

* **DGCA Scheduled Domestic Passenger Traffic:**
  * Official statistics published by the Directorate General of Civil Aviation (DGCA), Ministry of Civil Aviation (MoCA), Government of India.
  * Ingested dataset: CY 2025 monthly city-pair scheduled domestic passenger traffic (January to December 2025; 12 complete monthly reporting cycles).
  * Scope: 5 target trunk corridors consolidated into 60 canonical monthly city-pair records representing **10,168,752 annual scheduled domestic passengers**.
  * Basket Weights: DEL-BOM (32.21%), DEL-BLR (22.71%), BOM-BLR (19.54%), DEL-CCU (13.74%), BLR-HYD (11.80%). Sum = 100.00%.
  * Sensitivity Analysis: The traffic-weighted prototype index tracks the unweighted baseline across 15 daily observation periods with **$r = 0.938$ Pearson correlation** and **$2.71$ index points mean absolute divergence**.
* **Official Reference Fare Back-Testing:**
  * Marked as **methodologically pending**: No official historical airfare transaction dataset has been published by DGCA or MoSPI for these specific route-window cells. The back-test framework in `analysis/backtest.py` is configured to ingest external benchmark fares via `data/dgca/dgca_reference_fares.csv` whenever such audit data becomes available.

## 3. Measured Dataset Reconciliations (as of October 2026)

* **Collection Span:** 15 collection dates between 27 September 2026 and 26 October 2026.
* **Raw Dataset (`data/airfare_observations.csv`):** 15,165 total rows (14,615 real SerpApi observations + 550 synthetic gap-filling estimates across 22 non-collection dates).
* **Cleaned Dataset (`data/cleaned_airfare_observations.csv`):** 10,981 total rows (10,431 real observations + 550 synthetic reference rows).
* **Rejected Observations (`data/rejected_observations.csv`):** 4,184 rows (4,119 duplicate same-day snapshots safely preserved + 65 legacy invalid rows).
  * **Reconciliation:** $10,981 + 4,184 = 15,165$ (100% exact audit balance).
* **Base Date:** `2026-10-18 = 100.00`, providing 100% basket cell coverage ($25 / 25$ cells including T+45). Earlier dates (27 Sep – 17 Oct) maintain 20 cells (80% coverage $\ge$ 75% threshold) and are flagged with status `partial_coverage`.

## 4. Methodological & Technical Limitations

1. **Sample Basket Representation:** 5 high-density domestic metro routes and 5 booking horizons represent trunk corridors, not the entirety of Indian regional or remote air travel.
2. **Advertised vs. Transacted Fares:** Google Flights provides lowest advertised offer prices at search time, not actual ticket transaction prices or airline passenger yields.
3. **All-Inclusive Fare Aggregation:** SerpApi provides total fare in INR (base fare, fuel surcharge, airport fees, and GST combined); individual cost components cannot be isolated.
4. **Collection Discontinuity & Interpolation:** Fares are collected once daily. Uncollected days are interpolated with linear synthetic reference estimates in `analysis/fill_missing_dates.py`; synthetic values are strictly quarantined from the real-only index series.
5. **Fixed Booking Lead Horizon:** By fixing advance booking windows ($T+1$ to $T+45$), travel dates shift daily, introducing day-of-week demand variance inherent to airline yield management.
6. **Academic Prototype Status:** This index is strictly an academic demonstration prototype for augmenting the CPI. It is not an officially adopted index of MoSPI, DGCA, NSO, or the RBI.

## 5. Future Research & Development Scope

* Multi-month automated daily scheduled collection to establish multi-year seasonal baselines.
* Expansion of route sample to include Tier-2 and regional UDAN connectivity corridors.
* Direct validation against DGCA Economic Cell airline yield reports if made publicly available.
* Micro-econometric modeling of fuel surcharge passthrough into consumer airfares.
