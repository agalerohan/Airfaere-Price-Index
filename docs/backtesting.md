# Official DGCA Data Ingestion, Route Weighting & Back-Testing

**Status (Updated October 2026):**
- **DGCA Route Selection & Passenger Weighting:** **Complete & Integrated** (CY 2025 Scheduled Domestic Passenger Traffic; 10,168,752 annual passengers across 5 target metro routes).
- **Weighted Prototype Index:** **Active & Demonstrable** (15 daily index periods; correlation $r = 0.938$ with unweighted baseline).
- **Sensitivity Analysis Labeling:** Properly labeled as a volume sensitivity analysis, not an external fare back-test.
- **Reference Fare Back-Testing:** **Methodologically Pending** (Requires external historical government fare audit data; see Section 3).

---

## 1. Route Weighting with Official DGCA Passenger Traffic

In macroeconomic index construction (such as the Consumer Price Index by MoSPI), goods and services are weighted by their market expenditure or physical consumption volume. An unweighted index risks allowing lower-traffic routes to exert equal influence over national inflation figures as high-density trunk routes.

### 1.1 Ingested Official Data Source
- **Publishing Authority:** Directorate General of Civil Aviation (DGCA), Ministry of Civil Aviation, Government of India.
- **Dataset:** Scheduled Domestic Passenger Traffic (City-Pair Month-wise).
- **Timeframe:** Calendar Year 2025 (January to December 2025; 12 complete monthly reporting cycles).
- **Consolidation:** The original dataset contained supplementary directional rows in December 2025 with reversed city labels (`MUMBAI - BENGALURU` and `MUMBAI - DELHI`). These directional counts were reconciled into canonical city pairs, producing exactly 60 monthly records (5 routes × 12 months) without data loss.
- **File Locations:**
  - Raw archive: `data/official/dgca/processed/dgca_route_traffic.csv`
  - Active runtime file: `data/dgca/dgca_route_traffic.csv`

### 1.2 Target Route Traffic & Computed Basket Weights
Across all 12 months of CY 2025, the 5 target corridors handled **10,168,752 scheduled domestic passengers**:

| Route Code | Origin City | Destination City | Direction | 2025 Annual Passengers | Basket Weight ($w_r$) |
| :--- | :--- | :--- | :--- | :---: | :---: |
| **DEL-BOM** | Delhi | Mumbai | Southbound | 3,275,526 | **32.21%** |
| **DEL-BLR** | Delhi | Bengaluru | Southbound | 2,309,231 | **22.71%** |
| **BOM-BLR** | Mumbai | Bengaluru | Southbound | 1,987,047 | **19.54%** |
| **DEL-CCU** | Delhi | Kolkata | Eastbound | 1,397,161 | **13.74%** |
| **BLR-HYD** | Bengaluru | Hyderabad | Northbound | 1,199,787 | **11.80%** |
| **Total Basket** | | | | **10,168,752** | **100.00%** |

*Note on Directionality:* In accordance with price index convention, directional traffic counts matching the collected flight itineraries are utilized.

---

## 2. Weighted Prototype Index vs. Unweighted Baseline (Sensitivity Analysis)

Using the DGCA passenger weights, the pipeline calculates a traffic-weighted prototype index ($I_t^{\text{weighted}}$) alongside the unweighted geometric baseline ($I_t^{\text{unweighted}}$):

$$I_t^{\text{weighted}} = \sum_{r=1}^5 w_r \times \text{RouteIndex}_{r,t}$$

### Comparative Statistical Findings (15 Matched Daily Periods)
- **Pearson Correlation Coefficient ($r$):** **0.938** (93.8% tracking between weighted and unweighted movements).
- **Mean Absolute Divergence:** **2.71 index points**.
- **Maximum Divergence:** **6.13 index points** (observed on dates with sharp fare drops on Mumbai routes, which receive higher weight).
- **Methodological Characterization:** This comparison represents a sensitivity analysis evaluating how volume weighting impacts price volatility. It confirms that while the unweighted baseline captures the primary macro direction of airfare price movements, official volume weighting appropriately moderates volatility from regional routes (`BLR-HYD`) while prioritizing heavy trunk corridors (`DEL-BOM` and `DEL-BLR`).

---

## 3. Reference Fare Back-Testing Framework

To formally back-test the prototype index against historical government figures, an external reference dataset of actual ticket fares (rather than passenger counts) is required:

### How to Supply Reference Fares
If official historical fare benchmarks become available, populate `data/dgca/dgca_reference_fares.csv` following `data/dgca/dgca_reference_fares.template.csv`:
```csv
period,route,value_type,reference_value,unit,source_name,source_url,publication_date,notes
2026-09,DEL-BOM,average_fare_inr,7250.0,INR,DGCA Economic Cell Report,https://dgca.gov.in/...,2026-10-01,Economy one-way
```

When supplied, the pipeline will automatically rebase both series to their first overlapping month ($= 100$), calculate Root Mean Square Error (RMSE), Mean Absolute Difference (MAD), and statistical tracking error, exporting results to `data/backtest_results.csv` and `/api/backtest`.
