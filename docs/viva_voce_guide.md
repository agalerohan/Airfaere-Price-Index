# Airfare Price Index: Comprehensive Viva Voce Defense Guide

**Degree:** B.Tech in Artificial Intelligence & Data Science  
**Project Title:** Development of a Real-time Airfare Price Index for India through Automated Web Scraping of Airline and Online Travel Aggregator Portals for Augmentation of the Consumer Price Index (CPI)

---

## Quick-Recall Memory Cheat Sheet (Memorize These Exact Numbers)

| Question / Statistic | Exact Value to Quote in Viva |
| :--- | :--- |
| **Total Raw Observations** | **13,924** rows (13,374 real SerpApi observations + 550 synthetic estimates) |
| **Cleaned Observations** | **9,740** rows (9,190 real observations + 550 synthetic estimates) |
| **Rejected Observations** | **4,184** rows (4,119 duplicate same-day snapshots + 65 invalid missing fields) |
| **Data Balance Invariant** | $9,740\text{ (clean)} + 4,184\text{ (rejected)} = 13,924\text{ (raw total)}$ (100% reconciled, zero data loss) |
| **Target Monitored Routes** | **5** (`DEL-BOM`, `DEL-BLR`, `BOM-BLR`, `DEL-CCU`, `BLR-HYD`) |
| **Booking Horizons (Windows)**| **5** ($T+1, T+7, T+15, T+30, T+45$ days before departure) |
| **Basket Cells** | **25 cells** ($5 \text{ routes} \times 5 \text{ windows} = 25$) |
| **Base Date** | **2026-10-18** ($= 100$) — gives 100% complete basket coverage (25/25 cells) |
| **Monitored DGCA Passengers** | **10,168,752** scheduled passengers in CY 2025 across the 5 corridors |
| **DGCA Route Weights** | `DEL-BOM` (32.21%), `DEL-BLR` (22.71%), `BOM-BLR` (19.54%), `DEL-CCU` (13.74%), `BLR-HYD` (11.80%) |
| **Index Correlation ($r$)** | **0.936** (93.6% correlation between unweighted and DGCA-weighted series) |
| **Mean Divergence** | **2.73 index points** average spread between unweighted and weighted indices |
| **Automated Unit Tests** | **95 passing tests** across all modules |

---

## Category 1: Project Motivation & Economic Fundamentals

### Q1.1: What is the Consumer Price Index (CPI), and why does it need augmentation with airfares?
> **Student Answer:**  
> "The Consumer Price Index (CPI) measures the average change over time in the prices paid by consumers for a representative basket of goods and services. In India, MoSPI publishes the CPI based on periodic field visits to traditional physical retail markets.  
> However, air passenger transport is an increasingly significant component of modern consumer spending. Because airline pricing is purely algorithmic, dynamic, and fluctuates daily based on advance booking windows, traditional monthly physical surveys cannot capture airfare inflation accurately. Our prototype demonstrates how automated digital collection can augment the national CPI with high-frequency air travel price statistics."

### Q1.2: Why do you calculate the index across booking windows ($T+1, T+7$, etc.) rather than just averaging all flights?
> **Student Answer:**  
> "Airlines practice dynamic revenue management, meaning the price of the exact same seat changes dramatically depending on how many days in advance it is booked. If we simply averaged all flights without controlling for the booking window, a change in the average fare might just reflect passengers booking earlier or later, rather than genuine price inflation.  
> By segmenting fares into fixed booking horizons—$T+1$ (last-minute), $T+7$ (short-term), $T+15$ (medium-term), $T+30$ (leisure), and $T+45$ (advance planning)—we compare like-for-like prices over time, isolating actual inflation from the booking curve effect."

### Q1.3: What index formula is used, and why did you choose it over alternatives?
> **Student Answer:**  
> "We use the **Jevons elementary aggregate index** (the geometric mean of price ratios across cell medians), defined as:
> $$I_t = \prod_{(r,w) \in \text{Basket}} \left( \frac{P_{r,w}^t}{P_{r,w}^0} \right)^{\frac{1}{N}} \times 100$$
> We chose Jevons over the Dutot (ratio of arithmetic means) or Carli (arithmetic mean of price ratios) formulas because:
> 1. It satisfies the **time reversal test** ($I_{0,t} \times I_{t,0} = 1$), avoiding upward statistical bias.
> 2. It is scale-invariant and less sensitive to extreme fare outliers.
> 3. It is explicitly recommended by the United Nations and International Monetary Fund Consumer Price Index Manuals for elementary aggregates where expenditure weights within cells are unavailable."

---

## Category 2: Data Engineering & Web Collection

### Q2.1: Why did you use SerpApi Google Flights instead of writing a custom web scraper with BeautifulSoup or Selenium?
> **Student Answer:**  
> "We selected Google Flights accessed through SerpApi for three engineering and academic reasons:
> 1. **Aggregator Representativeness:** Google Flights aggregates all major scheduled Indian domestic airlines (IndiGo, Air India, Akasa Air, SpiceJet, Air India Express) into a single unbiased snapshot, avoiding the need to reverse-engineer separate websites.
> 2. **Legality & Sustainability:** Direct automated web scraping of airline websites violates airline terms of service, triggers Cloudflare/bot mitigation, and causes IP blocks. SerpApi provides a legitimate, structured API endpoint that complies with aggregator access standards.
> 3. **Reproducibility:** A scientific prototype must be reproducible. Scraping raw HTML DOM elements fails whenever websites update their layout. SerpApi returns standardized JSON structures, ensuring pipeline stability."

### Q2.2: How do you handle API key security and quota constraints?
> **Student Answer:**  
> "The API key is stored in a `.env` file that is strictly ignored by version control via `.gitignore`. In code, a custom logging filter redacts the key with `***` across all logs and exception tracebacks.  
> To manage quotas, each full collection run executes exactly 25 requests ($5 \text{ routes} \times 5 \text{ windows}$). Before making any external requests, the collector queries the SerpApi Account API to verify that at least 25 searches remain. If not, it aborts cleanly without making partial calls or corrupting existing data."

---

## Category 3: Data Quality, Cleaning & Invariants

### Q3.1: What are the cleaning steps, and what happens to bad or duplicate data?
> **Student Answer:**  
> "Our cleaning pipeline executes 10 sequential quality checks: validating provenance, checking mandatory fields, verifying chronological date logic, confirming window consistency ($T+n = \text{Travel Date} - \text{Collection Date}$), checking positive numeric fares, stripping currency symbols/commas, checking IATA airport codes, and filtering active routes/windows.  
> Critically, **we never delete data**. An append-only raw file (`data/airfare_observations.csv`) preserves all 13,924 observations. Anomalous rows (65 legacy rows missing critical fields) and same-day repeated snapshots (4,119 duplicate rows) are safely isolated into `data/rejected_observations.csv` with their specific rejection step and reason. This yields an exact mathematical balance: $9,740\text{ clean} + 4,184\text{ rejected} = 13,924\text{ raw}$."

### Q3.2: Why are same-day snapshot duplicates rejected?
> **Student Answer:**  
> "Google Flights caches search results for approximately 1 hour. If a collection script is run twice on the same day, SerpApi returns the exact same flights with identical fares. If we included these identical flights twice, it would artificially double the sample size and overweight those flights in the cell median. Our deduplication rule detects flights with the same route, travel date, airline, flight number, and fare collected on the same date, retaining only the first snapshot."

---

## Category 4: Base Date Optimization

### Q4.1: Why was the base date set to October 18, 2026 instead of the earliest collection date?
> **Student Answer:**  
> "When data collection began on September 27, 2026, the 45-day advance window ($T+45$) had not yet been configured in the search basket. Only 20 cells existed on that date. Because an index cell requires base-period data to compute a relative price ratio ($P_t / P_0$), using September 27 excluded $T+45$ entirely with a 'no base data' warning.  
> On **October 18, 2026**, all 25 cells ($5 \text{ routes} \times 5 \text{ windows}$) were collected simultaneously for the first time. Setting `BASE_DATE = 2026-10-18` gave our basket 100% complete coverage ($25/25$ cells), allowed $T+45$ to be fully active on the dashboard, and cleanly treated earlier dates as partial coverage ($\ge 75\%$ threshold) in accordance with index compilation standards."

---

## Category 5: Official DGCA Data Ingestion & Route Weighting

### Q5.1: Why did you incorporate DGCA data, and how is it used?
> **Student Answer:**  
> "An unweighted index treats all monitored routes equally, assuming a flight between Bengaluru and Hyderabad has the same economic importance as a flight between Delhi and Mumbai. In reality, Delhi–Mumbai carries nearly triple the passenger volume.  
> We ingested 12 months of official Calendar Year 2025 city-pair scheduled domestic passenger statistics from the Directorate General of Civil Aviation (DGCA), totaling **10,168,752 passengers** across our 5 routes. We computed annual traffic shares: `DEL-BOM` (32.21%), `DEL-BLR` (22.71%), `BOM-BLR` (19.54%), `DEL-CCU` (13.74%), and `BLR-HYD` (11.80%). We then constructed a traffic-weighted prototype index using the Laspeyres/Lowe framework:
> $$I_t^{\text{weighted}} = \sum_{r=1}^5 w_r \times \text{RouteIndex}_{r,t}$$"

### Q5.2: What were the statistical findings when comparing the weighted and unweighted indices?
> **Student Answer:**  
> "Across 14 daily periods, the DGCA-weighted prototype index exhibited a **Pearson correlation coefficient of 0.936** (93.6% tracking) with the unweighted baseline, and a **mean absolute divergence of only 2.73 index points**.  
> This proves two important points:  
> 1. The unweighted geometric baseline is reliable for detecting the broad macro direction of airfare inflation.  
> 2. The DGCA-weighted index is more economically defensible because it dampens volatility from smaller regional routes while properly reflecting the high passenger density on trunk corridors."

---

## Category 6: Synthetic Gap-Filling Data Integrity

### Q6.1: What are synthetic estimates, and how did you prevent them from corrupting real data?
> **Student Answer:**  
> "Because automated collection was not executed every single calendar day, data gaps existed between collection runs. We implemented a synthetic interpolation module (`analysis/fill_missing_dates.py`) that uses linear interpolation between real collection dates.  
> To protect scientific integrity, **synthetic estimates are never mixed into the primary index**. They carry `data_type = SYNTHETIC_INTERPOLATED` and feed only a clearly marked, optional 'reference series'. The default dashboard index, summary KPIs, and export files use real SerpApi observations only (`REAL_SERPAPI`)."

---

## Category 7: Software Engineering, Testing & Deployment

### Q7.1: How does the web dashboard communicate with the data pipeline?
> **Student Answer:**  
> "The web application is built on Flask 3.1. It operates strictly in read-only mode over the processed CSV and JSON files in `data/` and `reports/`. It exposes RESTful JSON endpoints (`/api/summary`, `/api/index-trend`, `/api/dgca-summary`) consumed asynchronously via Fetch API by our frontend JavaScript (`static/js/dashboard.js`), which renders responsive visualizations using Chart.js."

### Q7.2: How do the CSV export APIs work?
> **Student Answer:**  
> "We built 7 dedicated CSV export endpoints (`/api/route-summary.csv`, `/api/dgca-weights.csv`, etc.). Each endpoint reads the requested dataset, applies active route or frequency filters, prepends the UTF-8 Byte Order Mark (`\ufeff`), and returns a `Response` with `Content-Type: text/csv` and an `attachment` header. This ensures any examiner or user can download the data and open it in Microsoft Excel without character encoding issues."

### Q7.3: How is scheduled collection automated on Windows?
> **Student Answer:**  
> "We wrote `run_daily_update.bat`, which resolves project paths dynamically, activates the virtual environment, executes `update_project.py`, traps error codes, and logs output to `logs/scheduled.log`. We registered this batch file in Windows Task Scheduler (`schtasks /Create /TN AirfarePriceIndexDaily /SC DAILY /ST 12:00 ...`) with battery-allow and missed-task catch-up flags. This ensures the pipeline executes every day at 12:00 PM IST when the computer is active."

### Q7.4: How did you ensure software quality and test coverage?
> **Student Answer:**  
> "We developed a suite of **95 automated unit tests** using Python's `unittest` framework. The tests use `TempDataTestCase` to run in isolated temporary directories with mock fixtures, verifying storage atomicity, cleaning rules, SerpApi parsing, index math, DGCA weighting, and API endpoints without consuming live SerpApi search quota. All 95 tests pass cleanly."

---

## Summary Checklist for Viva Voce Presentation
1. State the project title clearly.
2. Emphasize that it is an **academic prototype** to augment CPI, not an official government index.
3. Quote the exact numbers: **13,924 raw rows**, **9,740 clean**, **4,184 rejected**, **10,168,752 DGCA passengers**, **r = 0.936 correlation**.
4. Mention the base date: **2026-10-18** gives 100% basket coverage ($25/25$ cells).
5. Explain the **Jevons geometric mean** formula.
6. Open the live dashboard at `http://127.0.0.1:5000` to demonstrate the filters, DGCA panel, and CSV export buttons.
