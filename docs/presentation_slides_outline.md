# Project Presentation Slides Outline (PPT Deck)

**Project Title:** Development of a Real-time Airfare Price Index for India through Automated Web Scraping of Airline and Online Travel Aggregator Portals for Augmentation of the Consumer Price Index (CPI)  
**Degree:** B.Tech in Artificial Intelligence & Data Science (Mini-Project)  
**Duration:** 10–15 Minutes Presentation

---

### Slide 1: Title & Introduction
- **Slide Title:** Development of a Real-Time Airfare Price Index for India
- **Subtitle:** Augmentation of the Consumer Price Index (CPI) using High-Frequency Web Aggregation & Official Civil Aviation Statistics
- **Candidate / Team Details:** [Your Name / Roll Number / Department of AI & Data Science]
- **Project Mentor:** [Faculty Name]
- **Key Visual:** System logo + Airfare Price Index Dashboard preview screenshot.
- **Speaker Notes:**
  > "Good morning, respected professors and external examiners. Today, I am presenting our mini-project on developing an academic prototype for a real-time Airfare Price Index for India. Our goal is to address the gap in measuring volatile air passenger transport costs to augment the Consumer Price Index using Google Flights data via SerpApi combined with official DGCA passenger volume weights."

---

### Slide 2: Problem Statement & Motivation
- **Slide Title:** Motivation: The Need for High-Frequency Airfare Indices
- **Key Points:**
  - **The CPI Gap:** In India, the Consumer Price Index (CPI) published by MoSPI primarily monitors retail consumer goods using periodic physical surveys. Airfares represent a high-growth expenditure category with rapid algorithmic price fluctuations that traditional monthly surveys miss.
  - **Dynamic Revenue Management:** Airlines adjust fares continuously using algorithmic yield management based on booking horizons ($T+1, T+7, T+30$).
  - **Challenge:** How can we build an automated, statistically sound, reproducible price index pipeline without violating airline terms of service or losing historical observations?
- **Speaker Notes:**
  > "Traditional price collection involves physical market visits. However, airline tickets are purely digital assets where prices fluctuate dynamically multiple times a day. By capturing online aggregator data at standardized advance booking windows, we can track real inflation trends in domestic civil aviation."

---

### Slide 3: Objectives & Project Scope
- **Slide Title:** Project Objectives & Research Scope
- **Key Points:**
  - **Live Data Source:** Automated extraction of domestic economy one-way fares using Google Flights data accessed through SerpApi.
  - **Corridor Coverage (5 High-Density Trunk Routes):**
    - Delhi ⇄ Mumbai (`DEL-BOM`)
    - Delhi ⇄ Bengaluru (`DEL-BLR`)
    - Mumbai ⇄ Bengaluru (`BOM-BLR`)
    - Delhi ⇄ Kolkata (`DEL-CCU`)
    - Bengaluru ⇄ Hyderabad (`BLR-HYD`)
  - **Advance Booking Horizons (5 Windows):**
    - $T+1$ (Emergency/Last-minute), $T+7$ (Near-term), $T+15$ (Standard), $T+30$ (Early leisure), $T+45$ (Advance planning).
  - **Official DGCA Weighting:** Incorporating 12 months of official 2025 Directorate General of Civil Aviation passenger traffic statistics.
  - **Deliverables:** Reusable data pipeline, daily/weekly/monthly index series, interactive Flask web dashboard, and 7 direct CSV export APIs.
- **Speaker Notes:**
  > "Our basket monitors 5 major metro trunk routes across 5 booking horizons, forming a 25-cell basket matrix. This structured sampling allows us to separate general price inflation from the dynamic booking curve effect."

---

### Slide 4: System Architecture & Data Flow
- **Slide Title:** End-to-End System Architecture
- **Key Points:**
  - **Architecture Diagram:** [Include Mermaid diagram from `docs/project_architecture.md`]
  - **Collection Layer:** Python collector interacting with SerpApi Google Flights API with automated quota checks.
  - **Storage Layer:** Append-only raw storage (`data/airfare_observations.csv`) with atomic disk writes and SHA-256 deterministic IDs.
  - **Processing & Cleaning:** 10-step data hygiene pipeline with audit trail for rejected observations.
  - **Calculation Engine:** Jevons elementary aggregate index computation.
  - **Presentation Layer:** Flask 3.1 web service with responsive Bootstrap 5 and Chart.js dashboard.
- **Speaker Notes:**
  > "Our system architecture emphasizes data engineering best practices. We enforce an append-only raw log invariant, meaning raw data is never mutated. Atomic file writing prevents file corruption even if files are open in Excel."

---

### Slide 5: Data Quality, Cleaning & Provenance
- **Slide Title:** Data Quality & Transparent Provenance
- **Key Points:**
  - **10 Sequential Validation Rules:**
    1. Provenance check (valid source & collector version)
    2. Critical field presence (non-null fares, dates, airports)
    3. Date format and chronological order validation
    4. Window consistency check ($T+n = \text{Travel Date} - \text{Collection Date}$)
    5. Numeric positive fare validation ($> 0$, non-null)
    6. Currency validation (INR only, symbol & comma stripping)
    7. IATA airport code validation
    8. Active route configuration filter
    9. Active booking window configuration filter
    10. Departure date mismatch verification
  - **Snapshot Deduplication:** Rejection of identical flight snapshots collected multiple times on the same date.
  - **Mathematical Reconciliation (Zero Data Loss):**
    $$\text{Raw Observations (13,924)} = \text{Cleaned (9,740)} + \text{Rejected (4,184)}$$
- **Speaker Notes:**
  > "A core academic requirement is transparency. We do not silently drop anomalous or duplicate records. Instead, 4,184 records (predominantly repeated intraday snapshots) are safely quarantined into `rejected_observations.csv` with explicit rule codes."

---

### Slide 6: Synthetic Gap Separation
- **Slide Title:** Data Integrity: Separation of Real vs. Synthetic Fares
- **Key Points:**
  - **The Principle:** In national economic statistics, synthetic or interpolated data must never be passed off as empirical market observations.
  - **Clear Provenance Flag:**
    - Real Observations: `data_type = REAL_SERPAPI` (13,374 raw / 9,190 clean rows).
    - Synthetic Estimates: `data_type = SYNTHETIC_INTERPOLATED` (550 rows).
  - **Methodology:** Linear interpolation used strictly to provide an unbroken reference series on dates where collection did not run.
  - **Dashboard Representation:** Real index is the primary solid line; synthetic values are clearly demarcated with dashed orange lines and warning badges.
- **Speaker Notes:**
  > "We maintain a strict separation of concerns. Synthetic estimates exist purely as an academic reference line to demonstrate continuity over collection gaps, ensuring our primary index reflects 100% genuine SerpApi search observations."

---

### Slide 7: Index Methodology & Base Date Optimization
- **Slide Title:** Elementary Aggregate Formula & Base Optimization
- **Key Points:**
  - **Cell Definition:** Route $r$ at Booking Horizon $w$ (e.g., `DEL-BOM` at $T+7$).
  - **Cell Representative Fare:**
    $$P_{r,w}^t = \text{Median}(p_{r,w,f}^t) \quad \text{for all flights } f$$
  - **Elementary Aggregate Index (Jevons Formulation):**
    $$I_t = \prod_{(r,w) \in \text{Basket}} \left( \frac{P_{r,w}^t}{P_{r,w}^0} \right)^{\frac{1}{N}} \times 100$$
  - **Base Date Selection:** **October 18, 2026**
    - First date where all 25 cells ($5 \text{ routes} \times 5 \text{ windows}$, including $T+45$) were populated.
    - Yields 100% basket coverage ($25/25$ cells) with zero base-period data warnings.
- **Speaker Notes:**
  > "We use the Jevons geometric formulation, recommended by the UN Consumer Price Index Manual for elementary aggregates. Setting our base date to October 18, 2026 ensured 100% complete basket coverage across all 25 cells, resolving the missing T+45 base data issue."

---

### Slide 8: Official DGCA Route Weighting Integration
- **Slide Title:** Weighting the Index: Official DGCA Passenger Data
- **Key Points:**
  - **The Problem:** An unweighted index assumes `DEL-BOM` (over 3.2M passengers) has equal economic weight as `BLR-HYD` (1.2M passengers).
  - **Ingested Data:** 12 months of CY 2025 Directorate General of Civil Aviation (DGCA) Scheduled Domestic Passenger Traffic.
  - **Annual Corridor Traffic (10,168,752 Passengers):**
    - `DEL-BOM`: **32.21%** (3,275,526 pax)
    - `DEL-BLR`: **22.71%** (2,309,231 pax)
    - `BOM-BLR`: **19.54%** (1,987,047 pax)
    - `DEL-CCU`: **13.74%** (1,397,161 pax)
    - `BLR-HYD`: **11.80%** (1,199,787 pax)
  - **Weighted Prototype Formula:**
    $$I_t^{\text{weighted}} = \sum_{r=1}^5 w_r \times \text{RouteIndex}_{r,t}$$
- **Speaker Notes:**
  > "To make our prototype defensible, we ingested official CY 2025 DGCA statistics. Delhi-Mumbai and Delhi-Bengaluru account for nearly 55% of all traffic across the monitored corridors. Using Laspeyres volume weights, we ensure high-volume economic arteries appropriately anchor the index."

---

### Slide 9: Statistical Comparison & Correlation
- **Slide Title:** Weighted vs. Unweighted Prototype Tracking
- **Key Points:**
  - **Correlation ($r$):** **0.936** (93.6% tracking between unweighted baseline and DGCA-weighted series).
  - **Mean Absolute Divergence:** **2.73 index points** across 14 daily periods.
  - **Maximum Divergence:** **6.13 points** (during high-volatility fare periods on `DEL-BOM`).
  - **Statistical Takeaway:**
    - The unweighted Jevons baseline accurately captures the macroeconomic direction of fare movements.
    - Official DGCA volume weighting dampens regional volatility and provides a statistically rigorous proxy for actual consumer air travel expenditure.
- **Speaker Notes:**
  > "Comparing the two series yields a high Pearson correlation of 0.936. The average spread is only 2.73 points. This shows that while an unweighted baseline is a strong heuristic, passenger weighting provides the precision needed for economic policy and inflation monitoring."

---

### Slide 10: Interactive Dashboard & UI Demonstration
- **Slide Title:** Flask Web Dashboard & Real-Time Visualization
- **Key Points:**
  - **Core Interface Features:**
    - Key Figures Grid: Latest index, representative fare, base comparison, collection status.
    - Trend Visualization: Switch between Real data, Synthetic reference, and DGCA-weighted prototype.
    - Dedicated DGCA Context Panel: Route traffic donut chart and responsive weight distribution bars.
    - Lead-Time Curve: Fare escalation by days before departure.
    - Airline Comparison & Price Changes: Cross-carrier median fares and same-flight price tracking.
    - Theme Toggle: Seamless Light/Dark mode with automatic chart contrast adjustment.
- **Speaker Notes:**
  > "We developed an interactive web dashboard using Flask and Chart.js. Evaluators can filter by route, booking window, airline, or date range. All charts and summary tables dynamically adjust to selected filters."

---

### Slide 11: Direct Data Export APIs & Automated Scheduling
- **Slide Title:** Production Engineering: CSV Exports & Task Automation
- **Key Points:**
  - **7 Direct CSV Export Endpoints:**
    - One-click Excel-compatible downloads with UTF-8 Byte Order Mark (`\ufeff`) across all panels (`/api/route-summary.csv`, `/api/dgca-weights.csv`, etc.).
  - **Automated Scheduling (`run_daily_update.bat`):**
    - Unattended daily execution via Windows Task Scheduler at 12:00 PM IST.
    - Path resolution, error handling, exit code logging, and battery catch-up settings.
  - **Academic Sampling Philosophy:**
    - Daily scheduled snapshot reflects official CPI collection timing rather than erratic 24/7 scraping, avoiding server overload and API quota exhaustion.
- **Speaker Notes:**
  > "For academic evaluation and data export, every dashboard panel includes an instant CSV download button with Excel BOM encoding. Automated daily collection is handled by a batch launcher integrated with Windows Task Scheduler."

---

### Slide 12: Conclusion, Limitations & Future Scope
- **Slide Title:** Conclusion & Future Research Directions
- **Key Points:**
  - **Accomplishments:**
    - Complete, working prototype tracking Indian domestic airfares across 5 routes and 5 horizons.
    - Cleaned 13,924 observations; ingested official DGCA 2025 traffic stats; 95 passing unit tests.
    - Demonstrable web dashboard with interactive filtering and 7 CSV export APIs.
  - **Limitations:**
    - Google Flights displays offered search prices, not actual completed bookings.
    - Base fare and airport taxes are bundled in total fare.
    - Limited to 5 routes; expansion to tier-2 UDAN routes would require higher API quotas.
  - **Future Scope:**
    - Machine learning fare forecasting (LSTM / Prophet).
    - Incorporation of seasonal base rebasing.
- **Speaker Notes:**
  > "In conclusion, we have built a reliable, end-to-end demonstrable academic prototype that bridges web data engineering and economic statistics. Thank you for your time, and I am now ready for your questions."
