# Real-Time Airfare Price Index for India (Academic Prototype)

> **Project Title:** Development of a Real-time Airfare Price Index for India through Automated Web Scraping of Airline and Online Travel Aggregator Portals for Augmentation of the Consumer Price Index (CPI).  
> **Course / Degree:** B.Tech in Artificial Intelligence & Data Science (Mini-Project).  
> **Core Theme:** Augmentation of the Consumer Price Index (CPI) with high-frequency digital airfare observations and official Directorate General of Civil Aviation (DGCA) passenger statistics.

[![Unit Tests](https://img.shields.io/badge/Unit%20Tests-95%20Passing-brightgreen)](tests/)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.13-blue)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-black)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/License-Academic%20Prototype-lightgrey)]()

---

## 1. Project Overview & Motivation

The Consumer Price Index (CPI) in India, published by the Ministry of Statistics and Programme Implementation (MoSPI), relies heavily on periodic physical surveys of brick-and-mortar retail markets. Air transportation represents a rapidly growing expenditure category with extreme price volatility driven by algorithmic dynamic pricing and advance booking horizons.

This academic prototype demonstrates how **automated digital airfare collection (via Google Flights through SerpApi)** combined with **official civil aviation passenger statistics (from DGCA)** can produce a high-frequency, defensible, and methodologically sound Airfare Price Index to augment traditional macroeconomic statistics.

> [!IMPORTANT]
> **Data Source:** Google Flights data accessed strictly through SerpApi. No unauthorized direct airline or OTA screen scraping is performed.  
> **Academic Disclaimer:** This is an academic research prototype. It is not an official Consumer Price Index, not a government-adopted metric, and is not consumed by the NSO, RBI, MoSPI, or DGCA.

---

## 2. Key Architecture & Features

1. **SerpApi Google Flights Collector:**
   - Samples 5 high-density domestic routes (`DEL-BOM`, `DEL-BLR`, `BOM-BLR`, `DEL-CCU`, `BLR-HYD`) across 5 standard booking windows ($T+1, T+7, T+15, T+30, T+45$).
   - Built-in quota pre-checks, exponential backoff retries, and automated secret redaction (`***`).
2. **10-Step Data Quality & Provenance Pipeline:**
   - Strict validation of currency, dates, fares, and airports.
   - Zero data loss: same-day snapshot duplicates and invalid rows are safely archived in `data/rejected_observations.csv` for auditability.
   - Clean separation of real collection observations (`REAL_SERPAPI`) and synthetic gap-filling estimates (`SYNTHETIC_INTERPOLATED`).
3. **Optimized Base Date & Index Methodology:**
   - Base Date: **2026-10-18 = 100**, achieving 100% basket coverage ($25/25$ route $\times$ window cells).
   - Jevons elementary aggregate index (geometric mean of price ratios across cell medians).
4. **Official DGCA Passenger Weighting:**
   - Ingested 12 months of CY 2025 DGCA scheduled domestic passenger data ($10,168,752$ total passengers).
   - Weighted prototype index tracking the unweighted baseline with **$r = 0.938$ correlation** and **$2.71$ points mean divergence** (sensitivity analysis).
5. **Interactive Flask 3.1 Web Dashboard:**
   - Responsive Bootstrap 5 + Chart.js interface with dark/light themes.
   - Interactive Route, Booking Window, Airline, and Series filters.
   - Dedicated DGCA Aviation Context Panel with traffic donut chart and route weight bars.
6. **7 Direct CSV Export Endpoints:**
   - Instant 1-click Excel-compatible CSV downloads with UTF-8 BOM (`\ufeff`) across all data panels.
7. **Automated Windows Scheduling:**
   - Out-of-the-box Windows Task Scheduler integration via [`run_daily_update.bat`](run_daily_update.bat).

---

## 3. Dataset Summary & Current Figures

| Metric | Current Count | Verification Details |
| :--- | :---: | :--- |
| **Total Raw Observations** | **15,165** | 14,615 real SerpApi observations + 550 synthetic gap-filling estimates across 22 dates |
| **Cleaned Observations** | **10,981** | 10,431 real flight observations + 550 synthetic estimates |
| **Rejected Observations** | **4,184** | 4,119 duplicate same-day snapshots + 65 legacy invalid rows (100% reconciled: $10,981 + 4,184 = 15,165$) |
| **Monitored Routes** | **5** | High-density domestic trunk corridors |
| **Booking Windows** | **5** | $T+1, T+7, T+15, T+30, T+45$ days before departure |
| **Basket Cell Coverage** | **25 / 25 (100%)** | Full matrix coverage on base date `2026-10-18` |
| **Monitored DGCA Passengers** | **10,168,752** | Official CY 2025 DGCA scheduled domestic city-pair traffic (60 monthly rows) |
| **Weighted Correlation ($r$)** | **0.938** | Sensitivity analysis correlation between unweighted baseline and DGCA-weighted prototype |
| **Automated Unit Tests** | **95 Passing** | 100% test pass rate across all modules (1 skipped by design) |

---

## 4. Quick Start (Windows PowerShell)

### Step 1: Environment Setup
```powershell
cd E:\miniprj\airfare-price-index
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env        # Add your SerpApi API key in .env
```

### Step 2: Command Reference

| Task | PowerShell Command |
| :--- | :--- |
| **Check configuration (dry-run, no quota used)** | `.\.venv\Scripts\python.exe update_project.py --dry-run` |
| **Rebuild pipeline from stored data (offline)** | `.\.venv\Scripts\python.exe update_project.py --skip-collection` |
| **Collect latest fares via SerpApi (uses quota)** | `.\.venv\Scripts\python.exe update_project.py` |
| **Launch web dashboard** | `.\.venv\Scripts\python.exe app.py` (open http://127.0.0.1:5000) |
| **Run unit test suite** | `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` |
| **Run batch update script** | `cmd /c "run_daily_update.bat --skip-collection"` |

---

## 5. API Reference

### JSON REST Endpoints
- `GET /api/summary`: Overview KPIs, latest index, base fare, collection status, and record counts.
- `GET /api/index-trend?frequency=daily&route=ALL&series=real`: Index time series with filters.
- `GET /api/dgca-summary`: DGCA passenger traffic, route weights, and weighted prototype index series.
- `GET /api/route-index`: Route-level index comparison for the latest period.
- `GET /api/lead-time`: Pooled median fare lead-time booking curve ($T+1$ to $T+45$).
- `GET /api/airline-summary`: Carrier fare comparison, median, mean, and comparability flags.
- `GET /api/price-changes`: Flight-level repeated fare tracking between collection dates.
- `GET /api/data-quality`: Cleaning steps breakdown, cell coverage matrix, and collection run log.
- `GET /api/observations`: Paginated flight observations with search, airline, and date filtering.

### Direct CSV Export Endpoints (UTF-8 BOM Excel-Compatible)
- `GET /api/index-series.csv`: Filtered price index series.
- `GET /api/dgca-weights.csv`: DGCA route passenger traffic and basket weights.
- `GET /api/weighted-index.csv`: Full DGCA traffic-weighted prototype index series.
- `GET /api/route-summary.csv`: Route-level fare statistics.
- `GET /api/lead-time.csv`: Booking lead-time curve data points.
- `GET /api/airline-summary.csv`: Airline market share and fare distribution.
- `GET /api/price-changes.csv`: Paired flight fare changes over time.
- `GET /api/observations.csv`: Filtered flight observation records.

---

## 6. Project Structure

```text
airfare-price-index/
├── config.py                  # Core configuration (routes, windows, base date, API keys)
├── storage.py                 # Atomic file writes, schema validation, lock concurrency
├── update_project.py          # Unified multi-stage pipeline runner
├── app.py                     # Flask 3.1 web service and JSON/CSV API endpoints
├── run_daily_update.bat       # Standalone Windows Task Scheduler batch launcher
├── collectors/
│   └── serpapi_collector.py   # SerpApi Google Flights client with quota protection
├── analysis/
│   ├── fill_missing_dates.py  # Synthetic reference series gap interpolation
│   ├── clean_data.py          # 10-step data cleaning, deduplication, and provenance
│   ├── analyze_data.py        # Fare statistics, coverage matrix, and report generation
│   ├── calculate_index.py     # Cell medians, Jevons geometric aggregate indices
│   └── backtest.py            # DGCA passenger traffic ingestion & route weighting
├── data/
│   ├── airfare_observations.csv          # Append-only raw dataset (15,165 rows)
│   ├── cleaned_airfare_observations.csv  # Cleaned analysis dataset (10,981 rows)
│   ├── rejected_observations.csv         # Audit log of rejected rows (4,184 rows)
│   ├── airfare_price_index.csv           # Combined index series (daily, weekly, monthly)
│   ├── weighted_prototype_index.csv      # DGCA traffic-weighted index series
│   ├── backtest_report.json              # DGCA comparison metrics (correlation r=0.938)
│   └── dgca/dgca_route_traffic.csv       # Ingested CY 2025 DGCA passenger statistics (60 rows)
├── reports/                   # Production CSV & Markdown analytical reports
│   ├── route_summary_report.csv / .md
│   ├── airline_market_share_report.csv / .md
│   ├── lead_time_booking_curve_report.csv / .md
│   ├── price_change_summary_report.csv / .md
│   └── data_quality_report.csv / .md
├── templates/index.html       # Responsive dashboard UI
├── static/
│   ├── css/style.css          # Design tokens (dark/light themes)
│   └── js/dashboard.js        # Dynamic filtering, Chart.js rendering, CSV link updater
├── tests/                     # 95 automated unit tests with mock isolation
└── docs/                      # Comprehensive project documentation & viva guides
    ├── setup_windows.md
    ├── project_architecture.md
    ├── index_methodology.md
    ├── data_dictionary.md
    ├── api_documentation.md
    ├── backtesting.md
    ├── presentation_slides_outline.md
    └── viva_voce_guide.md
```

---

## 7. Documentation & Presentation Assets

- [Windows Setup & Scheduled Collection Guide](docs/setup_windows.md)
- [System Architecture & Mermaid Flowcharts](docs/project_architecture.md)
- [Index Methodology & Base Date Optimization](docs/index_methodology.md)
- [Data Dictionary & Field Specifications](docs/data_dictionary.md)
- [REST & CSV API Documentation](docs/api_documentation.md)
- [Official DGCA Data & Route Weighting Report](docs/backtesting.md)
- [Project Presentation Slide Outline](docs/presentation_slides_outline.md)
- [Comprehensive Student Viva Voce Defense Guide](docs/viva_voce_guide.md)
#   A i r f a e r e - P r i c e - I n d e x  
 #   A i r f a e r e - P r i c e - I n d e x  
 