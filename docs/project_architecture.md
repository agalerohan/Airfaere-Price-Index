# Project Architecture & System Design

**Development of a Real-time Airfare Price Index for India through Automated Web Scraping of Airline and Online Travel Aggregator Portals for Augmentation of the Consumer Price Index (CPI)**

---

## 1. High-Level System Architecture Diagram

```mermaid
graph TD
    subgraph DataCollection["1. Data Ingestion & Collection Layer"]
        A[SerpApi Google Flights Engine] -->|JSON API / 25 searches daily| B[collectors/serpapi_collector.py]
        DGCA[DGCA Scheduled Domestic Traffic] -->|CY 2025 City-Pair Records| DGCAPrec[Official DGCA Ingestion]
    end

    subgraph StorageLayer["2. Data Provenance & Storage Layer"]
        B -->|Append-Only Invariant| C[(data/airfare_observations.csv<br/>13,924 raw observations)]
        DGCAPrec --> DGCACsv[(data/dgca/dgca_route_traffic.csv<br/>10.17M passengers)]
        C -.->|Atomic Temp Write / Retry Lock| Pending[(data/pending/)]
    end

    subgraph ProcessingLayer["3. Data Quality & Pipeline Layer"]
        C --> D[analysis/fill_missing_dates.py<br/>Synthetic Gap Filling]
        D --> E[analysis/clean_data.py<br/>10-Step Quality Rules]
        E -->|Rejected Rows| F[(data/rejected_observations.csv<br/>4,184 rows)]
        E -->|Clean Dataset| G[(data/cleaned_airfare_observations.csv<br/>9,740 rows)]
    end

    subgraph AnalyticalLayer["4. Index Construction & Statistics"]
        G --> H[analysis/analyze_data.py<br/>Summary & Flight Changes]
        H --> Rep[reports/*.csv & reports/*.md<br/>5 Production Reports]
        G --> I[analysis/calculate_index.py<br/>Jevons Geometric Formulation]
        I --> J[(data/airfare_price_index.csv<br/>Daily/Weekly/Monthly)]
        J & DGCACsv --> K[analysis/backtest.py<br/>DGCA Route Weighting]
        K --> L[(data/weighted_prototype_index.csv<br/>r=0.936, MAD=2.73 pts)]
        K --> M[(data/backtest_report.json)]
    end

    subgraph PresentationLayer["5. Application & Presentation Layer"]
        J & L & M & Rep --> N[app.py<br/>Flask 3.1 Web Service]
        N -->|REST JSON APIs| O[Dashboard UI<br/>Bootstrap 5 + Chart.js]
        N -->|Direct CSV Exports| P[Excel-Ready CSV Downloads<br/>7 Endpoints with UTF-8 BOM]
    end
```

---

## 2. Pipeline Execution Flowchart

```mermaid
sequenceDiagram
    autonumber
    actor Scheduler as Windows Task Scheduler (12:00 IST)
    participant Batch as run_daily_update.bat
    participant Pipeline as update_project.py
    participant Collector as serpapi_collector.py
    participant Cleaner as clean_data.py
    participant Engine as calculate_index.py
    participant Backtest as backtest.py
    participant Dashboard as Flask app.py

    Scheduler->>Batch: Trigger daily update
    Batch->>Pipeline: Execute pipeline (Python 3.13 .venv)
    Pipeline->>Collector: Check quota & sample 5 routes × 5 windows
    Collector-->>Pipeline: Save new raw observations (append-only)
    Pipeline->>Cleaner: Run 10 validation steps & deduplication
    Cleaner-->>Pipeline: Write cleaned & rejected datasets
    Pipeline->>Engine: Compute representative cell fares & Jevons index (Base: 2026-10-18)
    Engine-->>Pipeline: Generate daily, weekly, monthly index series
    Pipeline->>Backtest: Apply 2025 DGCA passenger weights (10.17M passengers)
    Backtest-->>Pipeline: Compare weighted prototype vs baseline (r=0.936)
    Pipeline-->>Batch: Pipeline completed (Exit Code 0)
    Batch-->>Scheduler: Logged to logs/scheduled.log
    Dashboard->>Dashboard: Live dashboard serves updated figures & CSV downloads
```

---

## 3. Component Details & Safety Invariants

### 3.1 Collector (`collectors/serpapi_collector.py`)
- **Single Source of Truth:** Google Flights search results accessed through SerpApi. No HTML screen scraping or headless browser bot that violates airline Terms of Service.
- **Quota Protection:** Checks available searches via SerpApi Account API before running. If remaining quota < 25 searches, halts cleanly without partial runs.
- **Credential Protection:** `SERPAPI_API_KEY` is loaded from `.env` and filtered through a custom logging filter (`***`). It is never logged, printed, or transmitted to the browser.
- **Currency & Symbol Parsing:** Handles INR symbols (`₹`, `INR`, `Rs`) and formatted comma strings (`10,878` → `10878.0`).

### 3.2 Storage Subsystem (`storage.py`)
- **Append-Only Raw Log:** `data/airfare_observations.csv` is strictly append-only. Later pipeline stages never mutate or overwrite original raw collection records.
- **Atomic File Writing:** Writes output to a temporary file in the same directory and uses `os.replace` to achieve atomic disk commits. Handles Windows file locking (e.g. if open in Excel) with exponential backoff retries.
- **Stable Observation IDs:** Generates deterministic 16-character SHA-256 hashes based on immutable flight properties (date, time, route, airline, flight number, fare).

### 3.3 Data Quality & Provenance (`analysis/clean_data.py`)
- **10 Sequential Cleaning Steps:** Enforces critical field presence, valid date chronology, matching travel windows, numeric positive fares, ISO currency codes, and snapshot deduplication.
- **Provenance Retention:** Rejected observations are not silently deleted; they are archived in `data/rejected_observations.csv` with the specific rule and reason for auditability.
- **Synthetic Gap Separation:** Real observations (`REAL_SERPAPI`) and synthetic estimates (`SYNTHETIC_INTERPOLATED`) are completely separated. Synthetic values only feed the optional reference series.

### 3.4 Index Calculation (`analysis/calculate_index.py`)
- **Cell Concept:** A cell is defined by Route $\times$ Booking Window (e.g., `DEL-BOM` at $T+7$).
- **Cell Representative Fare:** Unweighted median of cleaned flight fares within the cell period.
- **Aggregation Formula:** Jevons elementary aggregate index (geometric mean of relative price ratios across all matched basket cells).
- **Optimal Base Date:** `2026-10-18`, ensuring 100% basket cell coverage (25/25 cells) without any missing base-period data.

### 3.5 Official DGCA Route Weighting (`analysis/backtest.py`)
- **Official Aviation Statistics:** Integrated 2025 city-pair passenger traffic from the Directorate General of Civil Aviation (DGCA).
- **Laspeyres/Lowe Volume Weighting:**
  $$\text{Index}_t^{\text{weighted}} = \sum_{r=1}^5 w_r \times \text{RouteIndex}_{r,t} \quad \text{where} \quad w_r = \frac{\text{Passengers}_r}{\sum \text{Passengers}}$$
- **Divergence Metrics:** Demonstrates $r = 0.936$ correlation with the unweighted baseline, with mean divergence of $2.73$ index points across 14 daily periods.

### 3.6 Flask Dashboard & Export APIs (`app.py`, `templates/`, `static/`)
- **Flask 3.1 REST API:** Provides lightweight, secure JSON endpoints with standard envelopes and error handling.
- **Dynamic JavaScript Dashboard:** Vanilla CSS design tokens with Bootstrap 5 and Chart.js 4.4 supporting light/dark theme toggles.
- **Direct Excel CSV Exports:** 7 dedicated CSV endpoints with UTF-8 BOM (`\ufeff`) for instant 1-click download across all data panels.
