# DGCA Domestic Passenger Traffic Data Dictionary

## 1. Overview
This dataset contains official Indian domestic passenger aviation traffic statistics published by the **Directorate General of Civil Aviation (DGCA)**, Ministry of Civil Aviation, Government of India. The data quantifies monthly directional passenger flow between the five major city pairs monitored by the Airfare Price Index prototype.

## 2. Source Register & Provenance
- **Dataset Name:** City-Pair Wise Monthly Domestic Passenger Traffic Statistics
- **Publishing Authority:** Directorate General of Civil Aviation (DGCA), Government of India
- **Source Portal:** [https://www.dgca.gov.in](https://www.dgca.gov.in)
- **Reference Period:** Full Calendar Year 2025 (January to December 2025)
- **Download Date:** October 25, 2026
- **Storage Locations:**
  - Raw archive: `data/official/dgca/original/dgca_city_traffic_raw.csv`
  - Processed table: `data/official/dgca/processed/dgca_route_traffic.csv`
  - Active pipeline path: `data/dgca/dgca_route_traffic.csv`

## 3. Schema & Field Definitions

| Field Name | Type | Example | Description |
|---|---|---|---|
| `year` | Integer | `2025` | Calendar year of the reported traffic data. |
| `month` | Integer | `1` to `12` | Calendar month (1 = January, 12 = December). |
| `city_1` | String | `DELHI` | First city of the city pair, formatted in uppercase. |
| `city_2` | String | `MUMBAI` | Second city of the city pair, formatted in uppercase. |
| `passengers_city1_to_city2` | Integer | `304512` | Verified revenue passengers carried from `city_1` to `city_2`. |
| `passengers_city2_to_city1` | Integer | `275378` | Verified revenue passengers carried from `city_2` to `city_1`. |
| `source_name` | String | `DGCA City-Pair Monthly...` | Official citation title of the DGCA statistical publication. |
| `source_url` | String | `https://www.dgca.gov.in/...` | Canonical official URL of the publication. |
| `publication_date` | String | `2025-01-28` | Date of official report publication (YYYY-MM-DD). |

## 4. Route Matching and Basket Shares (2025 Reference Period)

| Route Code | City Pair | Direction | Annual Directional Passengers | Basket Share (Weight) |
|---|---|---|---|---|
| **DEL-BOM** | Delhi → Mumbai | One-way | **3,275,526** | **32.21%** |
| **DEL-BLR** | Delhi → Bengaluru | One-way | **2,309,231** | **22.71%** |
| **BOM-BLR** | Mumbai → Bengaluru | One-way | **1,987,047** | **19.54%** |
| **DEL-CCU** | Delhi → Kolkata | One-way | **1,397,161** | **13.74%** |
| **BLR-HYD** | Bengaluru → Hyderabad | One-way | **1,199,787** | **11.80%** |
| **TOTAL** | — | — | **10,168,752** | **100.00%** |

### 4.1 Data Cleaning & Canonical Route Consolidation
- **Source Verification:** In the raw DGCA data (`dgca_city_traffic_raw.csv`), December 2025 contained supplementary regional/non-scheduled domestic rows listed with reversed city headers (`MUMBAI - BENGALURU`: 2,029 / 1,569 pax, and `MUMBAI - DELHI`: 3,624 / 3,674 pax) alongside the primary rows (`BENGALURU - MUMBAI` and `DELHI - MUMBAI`).
- **Canonical Consolidation:** To ensure a clean, regular time series of exactly 60 rows (5 city pairs × 12 months), directional passenger counts from these supplementary entries were consolidated into the canonical pairs (`DELHI - MUMBAI` and `BENGALURU - MUMBAI`).
- **Sum Integrity:** Directional passenger counts DEL → BOM (308,186) and BOM → BLR (166,219) for December 2025 accurately reflect total reported passengers, preserving the verified annual total of 10,168,752 passengers and exact route weights summing to 100.00%.

## 5. Methodological Scope & Limitations
1. **Traffic vs. Fares:** DGCA passenger statistics measure volume (passengers flown), not airfares paid. They are used exclusively to derive representative route weights for an aggregated price index.
2. **Directional Flow:** The index measures one-way outbound flights (e.g., DEL → BOM); passenger flow is appropriately aggregated matching the outbound flight direction.
3. **Basket Scope:** Route weights represent passenger share *within the 5-route monitored basket*, not the entire Indian domestic aviation market.
4. **Sensitivity Analysis vs. Back-Testing:** Comparing the traffic-weighted prototype index against the unweighted baseline index is a *sensitivity analysis* to examine the impact of passenger volume weighting. It is NOT an external back-test. True fare-series back-testing remains marked as pending until an independent official fare benchmark dataset is published.
5. **Academic Usage:** This weighting system is an academic simulation to illustrate how real-time scraped OTA fares can be combined with official volume statistics to improve inflation index accuracy. It is not an officially adopted government index.

