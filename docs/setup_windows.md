# Setup on Windows

All commands are for **PowerShell**, run from the project folder.

## 1. Install

```powershell
cd E:\miniprj\airfare-price-index
python --version                      # 3.10 or newer (tested with 3.13)
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
python -m pip install -r requirements.txt
```

## 2. Configure the SerpApi key

```powershell
Copy-Item .env.example .env
notepad .env
```

Put your key after `SERPAPI_API_KEY=` and save. The key is read only by the collector. It is never printed, logged, written to a data file, or sent to the dashboard. `.env` is in `.gitignore`; never commit or share it. (An unused `DUFFEL_API_KEY` line in an older `.env` is ignored by the project and can be deleted.)

**Swapping to another key** (e.g. when the free quota runs out): open `.env` in Notepad, replace the value after `SERPAPI_API_KEY=`, save. No code change or restart is needed; the next run uses the new key. The value in `.env` always wins over a Windows environment variable of the same name. When a run stops because of quota or an invalid key, `logs\scheduled.log` and the dashboard show "ACTION NEEDED: replace SERPAPI_API_KEY in the .env file…", and the stored data is unchanged.

Check without using quota:

```powershell
python update_project.py --dry-run
```

It reports `SERPAPI_API_KEY: configured (value hidden)` and lists the 25 planned searches.

## 3. Collect data safely

* Each full run makes at most 25 searches (5 routes × 5 windows, `MAX_REQUESTS_PER_RUN` in `config.py`).
* Before a run the collector asks SerpApi's free Account API how many searches are left and stops if there are not enough.
* Repeating a run within the same day mostly returns SerpApi's cached result; those repeats are detected and not stored again.
* Smaller test run: `python collectors\serpapi_collector.py --routes DEL-BOM --windows 7`

```powershell
python update_project.py              # collect + clean + analyse + index + back-test
```

If SerpApi fails (quota, network, no results), the failure is logged per route/window in `data\collection_log.csv`, nothing is invented, and the previously stored data and outputs stay unchanged.

If the raw CSV is open in Excel while saving, the new rows are kept in `data\pending\` and added on the next run. Close Excel before running the pipeline.

## 4. Rebuild without using quota

```powershell
python update_project.py --skip-collection
```

## 5. Dashboard

```powershell
python app.py
```

Open http://127.0.0.1:5000. Press CTRL+C to stop. After a pipeline run, refresh the browser.

## 6. Tests

```powershell
python -m unittest discover -s tests -v
```

No test calls SerpApi. The optional live test spends **one** search:

```powershell
$env:RUN_SERPAPI_LIVE_TEST = "1"
python -m unittest discover -s tests -p "test_serpapi_live.py" -v
Remove-Item Env:RUN_SERPAPI_LIVE_TEST
```

## 7. Scheduled collection (Windows Task Scheduler)

The project is **not** a continuous 24/7 web scraping bot. Following official economic statistical practices (such as Ministry of Statistics & Programme Implementation price monitoring), prices are sampled at a fixed, consistent reference time each day (default: **12:00 PM IST**).

One run per day produces at most 25 searches (5 routes × 5 windows = 25 searches/day ≈ 750/month, within the SerpApi free academic tier).

### 7.1 The Automated Batch Script (`run_daily_update.bat`)

The project root includes `run_daily_update.bat`. This script:
1. Resolves the project directory automatically (`%~dp0`), avoiding hardcoded paths.
2. Creates the `logs\` directory if missing.
3. Activates the Python virtual environment (`.venv`).
4. Executes `update_project.py` with full stdout and stderr redirection to `logs\scheduled.log`.
5. Logs execution timestamps, exit codes, and explicit `[SUCCESS]` or `[FAILURE]` status.
6. Forwards optional flags (e.g., `run_daily_update.bat --skip-collection`).

### 7.2 Method A: Register via PowerShell / Command Prompt (Recommended)

Open PowerShell and register the scheduled task in a single command:

```powershell
# Create daily task scheduled at 12:00 PM (runs run_daily_update.bat)
schtasks /Create /TN "AirfarePriceIndexDaily" /SC DAILY /ST 12:00 /TR "E:\miniprj\airfare-price-index\run_daily_update.bat" /F
```

Configure battery and catch-up settings so the task runs even if the laptop is on battery power or was asleep at 12:00 PM:

```powershell
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Set-ScheduledTask -TaskName "AirfarePriceIndexDaily" -Settings $settings
```

### 7.3 Method B: Graphical Setup (Task Scheduler GUI)

If you prefer using the Windows GUI:
1. Press `Win + R`, type `taskschd.msc`, and press **Enter**.
2. In the right pane, click **Create Basic Task...**.
3. **Name:** `Airfare Price Index Daily Update`. Click **Next**.
4. **Trigger:** Select **Daily**, recur every 1 day, start at `12:00:00 PM`. Click **Next**.
5. **Action:** Select **Start a program**. Click **Next**.
6. **Program/script:** Browse and select `E:\miniprj\airfare-price-index\run_daily_update.bat`.
7. **Start in (optional):** Enter `E:\miniprj\airfare-price-index`. Click **Next**.
8. Check **Open the Properties dialog for this task when I click Finish**, then click **Finish**.
9. In the **Properties** dialog:
   - On the **Conditions** tab, uncheck *"Start the task only if the computer is on AC power"*.
   - On the **Settings** tab, check *"Run task as soon as possible after a scheduled start is missed"*.
   - Click **OK**.

### 7.4 Managing and Testing the Scheduled Task

```powershell
# Manually trigger a test run immediately:
schtasks /Run /TN "AirfarePriceIndexDaily"

# Check the status, last run time, and next scheduled time:
schtasks /Query /TN "AirfarePriceIndexDaily" /V /FO LIST

# View the execution log:
Get-Content logs\scheduled.log -Tail 30

# Delete the scheduled task if needed:
schtasks /Delete /TN "AirfarePriceIndexDaily" /F
```

### 7.5 Academic & Viva Voce Q&A on Automation

**Q: Why use a scheduled daily snapshot instead of real-time scraping every minute?**
> **Answer:** In official economic price statistics (e.g., Consumer Price Index by MoSPI and UK ONS), price collectors sample prices at regular, predefined intervals (daily or weekly) at a fixed reference time. Continuous minute-by-minute scraping introduces intraday volatility, dynamic revenue management noise, server rate-limiting, and exhausts API quotas without adding meaningful statistical value to a macroeconomic price index. A daily snapshot at 12:00 PM IST aligns with standardized statistical sampling theory while remaining reproducible and computationally sustainable.

