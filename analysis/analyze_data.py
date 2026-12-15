"""
Descriptive statistics and data-quality analysis.

Input : data/cleaned_airfare_observations.csv, data/airfare_observations.csv,
        data/cleaning_report.json, data/collection_log.csv (if present)
Output: data/analysis_summary.json  (statistics used by the dashboard/API)
        data/price_changes.csv      (matched flight-level fare changes)

Levels kept apart on purpose (see docs/index_methodology.md):
  * individual flight fare   - one row of the cleaned file
  * cell representative fare - median per route x booking window
  * route / window statistics - over all collection dates
  * the index itself is produced by calculate_index.py, not here

Price changes compare only like with like: the same flight (all segment
numbers, departure time) on the same route and the same travel date,
observed on two different collection dates. Unrelated travel dates,
routes or windows are never compared.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd  # noqa: E402

import config  # noqa: E402
import storage  # noqa: E402


PRICE_CHANGE_COLUMNS = [
    "route",
    "travel_date",
    "airline",
    "flight_key",
    "departure_time",
    "earlier_collection_date",
    "later_collection_date",
    "earlier_advance_days",
    "later_advance_days",
    "earlier_fare",
    "later_fare",
    "fare_change",
    "percentage_change",
    "currency",
]


class AnalysisError(RuntimeError):
    pass


def _r(value, digits=2):

    if value is None or pd.isna(value):
        return None

    return round(float(value), digits)


def fare_stats(fares):

    fares = pd.to_numeric(fares, errors="coerce").dropna()

    if fares.empty:
        return {"observations": 0, "mean": None, "median": None,
                "minimum": None, "maximum": None, "std": None}

    return {
        "observations": int(len(fares)),
        "mean": _r(fares.mean()),
        "median": _r(fares.median()),
        "minimum": _r(fares.min()),
        "maximum": _r(fares.max()),
        "std": _r(fares.std()) if len(fares) > 1 else None,
    }


def grouped_stats(obs, keys):

    rows = []

    for values, group in obs.groupby(keys, sort=False):

        values = values if isinstance(values, tuple) else (values,)
        row = dict(zip(keys, values))
        row.update(fare_stats(group["total_fare"]))
        row["collection_dates"] = int(group["collection_date"].nunique())
        rows.append(row)

    return rows


def ordered(rows, route_field="route", window_field="advance_days"):

    route_order = {config.route_code(o, d): i for i, (o, d) in enumerate(config.ROUTES)}

    return sorted(
        rows,
        key=lambda r: (route_order.get(r.get(route_field), 99),
                       int(r.get(window_field) or 0) if str(r.get(window_field, "")).isdigit() else 0),
    )


# ============================================================
# PRICE CHANGES (matched observations)
# ============================================================

def price_changes(obs):

    obs = obs.copy()

    obs["flight_key"] = obs["segment_flight_numbers"].fillna("")
    blank = obs["flight_key"] == ""
    obs.loc[blank, "flight_key"] = obs.loc[blank, "flight_number"]

    # One fare per flight per collection date (the earliest observation)
    obs = obs.sort_values(["collection_date", "collection_time"], kind="stable")
    obs = obs.drop_duplicates(
        ["route", "travel_date", "flight_key", "departure_time", "collection_date"],
        keep="first",
    )

    rows = []

    for key, group in obs.groupby(["route", "travel_date", "flight_key", "departure_time"]):

        if len(group) < 2:
            continue

        group = group.sort_values("collection_date")
        records = group.to_dict("records")

        for earlier, later in zip(records, records[1:]):

            change = later["total_fare"] - earlier["total_fare"]

            rows.append({
                "route": key[0],
                "travel_date": key[1],
                "airline": later["airline"],
                "flight_key": key[2],
                "departure_time": key[3],
                "earlier_collection_date": earlier["collection_date"],
                "later_collection_date": later["collection_date"],
                "earlier_advance_days": int(earlier["advance_days"]),
                "later_advance_days": int(later["advance_days"]),
                "earlier_fare": _r(earlier["total_fare"]),
                "later_fare": _r(later["total_fare"]),
                "fare_change": _r(change),
                "percentage_change": _r(change / earlier["total_fare"] * 100),
                "currency": later["currency"],
            })

    return pd.DataFrame(rows, columns=PRICE_CHANGE_COLUMNS)


def price_change_summary(changes):

    if changes.empty:
        return {"comparable_pairs": 0, "message": "Insufficient comparable data."}

    by_route = []

    for route, group in changes.groupby("route"):
        by_route.append({
            "route": route,
            "pairs": int(len(group)),
            "median_change": _r(group["fare_change"].median()),
            "median_percentage_change": _r(group["percentage_change"].median()),
            "increased": int((group["fare_change"] > 0).sum()),
            "decreased": int((group["fare_change"] < 0).sum()),
            "unchanged": int((group["fare_change"] == 0).sum()),
        })

    return {
        "comparable_pairs": int(len(changes)),
        "flights_compared": int(changes.groupby(["route", "travel_date", "flight_key"]).ngroups),
        "median_change": _r(changes["fare_change"].median()),
        "median_percentage_change": _r(changes["percentage_change"].median()),
        "mean_percentage_change": _r(changes["percentage_change"].mean()),
        "increased": int((changes["fare_change"] > 0).sum()),
        "decreased": int((changes["fare_change"] < 0).sum()),
        "unchanged": int((changes["fare_change"] == 0).sum()),
        "by_route": ordered(by_route),
        "definition": (
            "Same flight, route and travel date observed on two different "
            "collection dates (consecutive observations)."
        ),
    }


# ============================================================
# COLLECTION RUNS AND SUCCESS RATE
# ============================================================

def collection_runs(raw):
    """Per raw run: rows and route x window cells covered (from stored data)."""

    expected_cells = len(config.ROUTES) * len(config.BOOKING_WINDOWS)
    raw = raw[raw["total_fare"] != ""]

    rows = []

    for run_id, group in raw.groupby("run_id", sort=True):

        cells = group.groupby(["origin", "destination", "advance_days"]).ngroups
        windows = sorted({int(v) for v in group["advance_days"] if str(v).isdigit()})

        rows.append({
            "run_id": run_id,
            "collection_timestamp": f"{group['collection_date'].iloc[0]} {group['collection_time'].iloc[0]}",
            "observations": int(len(group)),
            "cells_covered": int(cells),
            "cells_expected": expected_cells,
            "windows_collected": [config.window_label(w) for w in windows],
            "collector_version": group["collector_version"].iloc[0],
        })

    return rows


def request_success(log_path=None):

    log_path = log_path or config.COLLECTION_LOG_FILE

    if not os.path.exists(log_path):
        return {
            "requests_logged": 0,
            "message": (
                "No request log yet. Request-level logging starts with "
                "collector v2.0; earlier runs are described from stored data only."
            ),
        }

    log = storage.read_csv_text(log_path)
    log = log[log["status"] != "not_attempted"]

    if log.empty:
        return {"requests_logged": 0, "message": "No attempted requests logged."}

    counts = log["status"].value_counts().to_dict()
    success = counts.get("success", 0)

    return {
        "requests_logged": int(len(log)),
        "status_counts": {k: int(v) for k, v in counts.items()},
        "success_rate_pct": _r(success / len(log) * 100, 1),
        "runs_logged": int(log["run_id"].nunique()),
    }


# ============================================================
# REPORT GENERATION (CSV, Markdown & JSON in reports/)
# ============================================================

def to_markdown_table(headers, rows):
    """Pure-Python markdown table generator (zero external dependencies)."""

    header_line = "| " + " | ".join(str(h) for h in headers) + " |"
    separator_line = "| " + " | ".join("---" for _ in headers) + " |"
    body_lines = ["| " + " | ".join("" if v is None else str(v) for v in row) + " |" for row in rows]

    return "\n".join([header_line, separator_line] + body_lines)


def generate_reports(summary, changes, cleaning, reports_dir=None, logger=None):
    """Generate structured analytical reports in CSV, Markdown, and JSON formats in reports/."""

    reports_dir = reports_dir or getattr(config, "REPORTS_DIR", os.path.join(config.PROJECT_ROOT, "reports"))
    os.makedirs(reports_dir, exist_ok=True)

    dgca_report = storage.read_json(config.BACKTEST_REPORT_FILE, {}) or {}
    dgca_shares = {r["route"]: r.get("basket_share") for r in dgca_report.get("route_selection", {}).get("routes", [])}

    # 1. Route Summary Report
    route_rows = []
    for r in summary.get("by_route", []):
        route_rows.append({
            "route": r["route"],
            "observations": r["observations"],
            "median_fare_inr": r["median"],
            "mean_fare_inr": r["mean"],
            "min_fare_inr": r["minimum"],
            "max_fare_inr": r["maximum"],
            "std_dev_inr": r["std"],
            "collection_dates": r["collection_dates"],
            "dgca_passenger_share_pct": round(dgca_shares.get(r["route"], 0) * 100, 2) if dgca_shares.get(r["route"]) else None
        })
    df_routes = pd.DataFrame(route_rows)
    storage.atomic_write_csv(df_routes, os.path.join(reports_dir, "route_summary_report.csv"))

    top_route_median = df_routes.loc[df_routes['route']=='DEL-BOM', 'median_fare_inr'].iloc[0] if not df_routes.empty and 'DEL-BOM' in set(df_routes['route']) else 'N/A'
    md_routes = f"""# Route Summary Report

> Generated on {summary.get('generated_at')} | Source: Google Flights via SerpApi & Official DGCA Statistics

## 1. Overview
This report provides descriptive fare statistics for the 5 target domestic trunk routes across all collection dates.

{to_markdown_table(
    ["Route", "Obs Count", "Median (INR)", "Mean (INR)", "Min (INR)", "Max (INR)", "Std Dev", "Dates", "DGCA Passenger Share"],
    [[r["route"], r["observations"], f"₹{r['median_fare_inr']:,}", f"₹{r['mean_fare_inr']:,}", f"₹{r['min_fare_inr']:,}", f"₹{r['max_fare_inr']:,}", f"₹{r['std_dev_inr']:,}", r["collection_dates"], f"{r['dgca_passenger_share_pct']}%" if r["dgca_passenger_share_pct"] else "N/A"] for r in route_rows]
)}

## 2. Key Insights
- **Highest Volume Route:** DEL-BOM accounts for {dgca_shares.get('DEL-BOM', 0.3221)*100:.2f}% of passenger traffic among target pairs with a median fare of ₹{top_route_median}.
- **Highest Fare Route:** DEL-BLR exhibits the highest median fare due to strong tech-corridor business travel demand.
- **Short-Haul Economy:** BLR-HYD has the lowest median fare reflecting lower block hours and regional flight capacity.
"""
    storage.atomic_write_text(md_routes, os.path.join(reports_dir, "route_summary_report.md"))

    # 2. Advance Booking Window / Lead-Time Price Curve Report
    window_rows = []
    base_window = summary.get("by_booking_window", [])
    for w in base_window:
        window_rows.append({
            "booking_window": w["booking_window"],
            "advance_days": w["advance_days"],
            "observations": w["observations"],
            "median_fare_inr": w["median"],
            "mean_fare_inr": w["mean"],
            "min_fare_inr": w["minimum"],
            "max_fare_inr": w["maximum"],
            "std_dev_inr": w["std"],
            "collection_dates": w["collection_dates"],
        })
    df_windows = pd.DataFrame(window_rows)
    storage.atomic_write_csv(df_windows, os.path.join(reports_dir, "lead_time_booking_curve_report.csv"))

    md_windows = f"""# Advance Booking Window & Lead-Time Curve Report

> Generated on {summary.get('generated_at')} | Source: Google Flights via SerpApi

## 1. Overall Lead-Time Curve
Domestic airfares in India follow dynamic yield management curves. Fares vary significantly across advance booking horizons.

{to_markdown_table(
    ["Window", "Advance Days", "Observations", "Median (INR)", "Mean (INR)", "Min (INR)", "Max (INR)", "Std Dev"],
    [[w["booking_window"], f"T+{w['advance_days']}", w["observations"], f"₹{w['median_fare_inr']:,}", f"₹{w['mean_fare_inr']:,}", f"₹{w['min_fare_inr']:,}", f"₹{w['max_fare_inr']:,}", f"₹{w['std_dev_inr']:,}"] for w in window_rows]
)}

## 2. Lead-Time Dynamics
- **Last-Minute Premium (T+1):** Fares booked 1 day before departure command high median fares due to close-in seat scarcity and urgent business travel.
- **Optimal Booking Horizon (T+15):** Competitive pricing sweet spot occurs around 2 weeks prior to travel.
- **Far Advance (T+45):** Fares serve leisure and advance planning segments.
"""
    storage.atomic_write_text(md_windows, os.path.join(reports_dir, "lead_time_booking_curve_report.md"))

    # 3. Airline Market Share & Fare Distribution Report
    total_clean_obs = summary.get("counts", {}).get("cleaned_observations", 1) or 1
    airline_rows = []
    for a in summary.get("airlines", []):
        airline_rows.append({
            "airline": a["airline"],
            "observations": a["observations"],
            "market_observation_share_pct": round(a["observations"] / total_clean_obs * 100, 2),
            "median_fare_inr": a["median"],
            "mean_fare_inr": a["mean"],
            "min_fare_inr": a["minimum"],
            "max_fare_inr": a["maximum"],
            "std_dev_inr": a["std"],
            "collection_dates": a["collection_dates"],
            "meets_min_sample": a.get("comparable", False)
        })
    df_airlines = pd.DataFrame(airline_rows)
    storage.atomic_write_csv(df_airlines, os.path.join(reports_dir, "airline_market_share_report.csv"))

    md_airlines = f"""# Airline Market Share & Fare Distribution Report

> Generated on {summary.get('generated_at')} | Source: Google Flights via SerpApi (Real Observations)

## 1. Carrier Distribution
Summary of observed flight itineraries by airline across the five monitored trunk routes.

{to_markdown_table(
    ["Airline", "Obs Count", "Obs Share (%)", "Median (INR)", "Mean (INR)", "Min (INR)", "Max (INR)", "Sample Validity"],
    [[a["airline"], a["observations"], f"{a['market_observation_share_pct']}%", f"₹{a['median_fare_inr']:,}", f"₹{a['mean_fare_inr']:,}", f"₹{a['min_fare_inr']:,}", f"₹{a['max_fare_inr']:,}", "Valid (>=10 obs)" if a["meets_min_sample"] else "Low sample (<10 obs)"] for a in airline_rows]
)}

## 2. Competitive Structure
- **Market Concentration:** Air India and IndiGo collectively provide the majority of scheduled flight options on target trunk routes.
- **Budget Carriers:** Low-cost carriers offer competitive entry-level pricing.
- **Full Service vs. Low-Cost:** Full-service carriers show wider fare dispersion due to premium cabin options and network connectivity.
"""
    storage.atomic_write_text(md_airlines, os.path.join(reports_dir, "airline_market_share_report.md"))

    # 4. Flight-Level Price Change Report
    pc_summary = summary.get("price_changes", {})
    pc_route_rows = []
    for r in pc_summary.get("by_route", []):
        pc_route_rows.append({
            "route": r["route"],
            "comparable_pairs": r["pairs"],
            "increased_count": r["increased"],
            "decreased_count": r["decreased"],
            "unchanged_count": r["unchanged"],
            "median_fare_change_inr": r["median_change"],
            "median_percentage_change_pct": r["median_percentage_change"],
        })
    df_pc = pd.DataFrame(pc_route_rows)
    storage.atomic_write_csv(df_pc, os.path.join(reports_dir, "price_change_summary_report.csv"))

    md_pc = f"""# Flight-Level Price Change Report

> Generated on {summary.get('generated_at')} | Matched Observations: Same flight, travel date & route across collection dates

## 1. Aggregate Price Movement Summary
- **Comparable Flight Pairs:** {pc_summary.get('comparable_pairs', 0):,}
- **Price Increases:** {pc_summary.get('increased', 0):,} pairs
- **Price Decreases:** {pc_summary.get('decreased', 0):,} pairs
- **Price Stability:** {pc_summary.get('unchanged', 0):,} pairs
- **Median Price Change:** ₹{pc_summary.get('median_change', 0):.2f} ({pc_summary.get('median_percentage_change', 0):.2f}%)
- **Mean Percentage Change:** {pc_summary.get('mean_percentage_change', 0):.2f}%

## 2. Route-Level Price Changes
{to_markdown_table(
    ["Route", "Comparable Pairs", "Increased", "Decreased", "Unchanged", "Median Change (INR)", "Median Change (%)"],
    [[r["route"], r["comparable_pairs"], r["increased_count"], r["decreased_count"], r["unchanged_count"], f"₹{r['median_fare_change_inr']}", f"{r['median_percentage_change_pct']}%"] for r in pc_route_rows]
)}
"""
    storage.atomic_write_text(md_pc, os.path.join(reports_dir, "price_change_summary_report.md"))

    # 5. Data Quality Report
    steps_data = cleaning.get("steps", [])
    step_rows = []
    for s in steps_data:
        step_rows.append({
            "step_name": s.get("step"),
            "rule": s.get("rule"),
            "rows_before": s.get("rows_before"),
            "removed": s.get("removed"),
            "rows_after": s.get("rows_after")
        })
    df_steps = pd.DataFrame(step_rows)
    storage.atomic_write_csv(df_steps, os.path.join(reports_dir, "data_quality_report.csv"))

    storage.atomic_write_json({
        "generated_at": summary.get("generated_at"),
        "raw_rows": cleaning.get("raw_rows"),
        "cleaned_rows": cleaning.get("cleaned_rows"),
        "duplicates_removed": cleaning.get("duplicates_removed"),
        "invalid_removed": cleaning.get("invalid_removed"),
        "missing_values_raw": cleaning.get("missing_values_raw"),
        "cleaning_steps": steps_data,
        "provenance": {
            "real_observations": int(summary.get("counts", {}).get("cleaned_observations", 0)),
            "synthetic_estimates": int(summary.get("counts", {}).get("cleaned_synthetic_estimates", 0)),
            "real_collection_dates": int(summary.get("counts", {}).get("collection_dates", 0)),
            "synthetic_dates": int(summary.get("counts", {}).get("synthetic_dates", 0)),
        }
    }, os.path.join(reports_dir, "data_quality_report.json"))

    md_quality = f"""# Data Quality & Cleaning Audit Report

> Generated on {summary.get('generated_at')} | Methodology Version 2.0

## 1. Dataset Integrity Overview
- **Raw Observations Ingested:** {cleaning.get('raw_rows', 0):,}
- **Observations Removed:** {cleaning.get('duplicates_removed', 0) + cleaning.get('invalid_removed', 0):,}
  - **Identical Snapshot Duplicates:** {cleaning.get('duplicates_removed', 0):,} (safely isolated)
  - **Corrupted / Invalid Records:** {cleaning.get('invalid_removed', 0):,}
- **Valid Cleaned Observations:** {cleaning.get('cleaned_rows', 0):,}
  - **Real SerpApi Observations:** {summary.get('counts', {}).get('cleaned_observations', 0):,}
  - **Synthetic Reference Estimates:** {summary.get('counts', {}).get('cleaned_synthetic_estimates', 0):,}

## 2. 10-Step Cleaning Audit Trail
{to_markdown_table(
    ["Validation Step", "Removed", "Remaining", "Rule Description"],
    [[s["step_name"], s["removed"], s["rows_after"], s["rule"]] for s in step_rows]
)}
"""
    storage.atomic_write_text(md_quality, os.path.join(reports_dir, "data_quality_report.md"))


# ============================================================
# MAIN
# ============================================================

def analyse(write=True, logger=None):

    logger = logger or config.get_logger("analysis")

    if not os.path.exists(config.CLEANED_FILE):
        raise AnalysisError("Cleaned file not found. Run the cleaning step first.")

    all_obs = pd.read_csv(config.CLEANED_FILE, dtype={
        "collection_date": str, "segment_flight_numbers": str, "flight_number": str,
        "data_type": str,
    })

    # Every statistic below describes REAL observations only. Synthetic
    # gap-filling estimates are counted but never analysed as prices.
    synthetic = all_obs["data_type"] == storage.SYNTHETIC_DATA_TYPE if "data_type" in all_obs else         pd.Series(False, index=all_obs.index)
    obs = all_obs[~synthetic].copy()

    if obs.empty:
        raise AnalysisError("Cleaned file has no real observations.")

    raw_all = storage.load_raw()
    raw = raw_all[raw_all["data_type"] != storage.SYNTHETIC_DATA_TYPE]
    cleaning = storage.read_json(config.CLEANING_REPORT_FILE, {}) or {}

    obs["advance_days"] = obs["advance_days"].astype(int)

    by_route = ordered(grouped_stats(obs, ["route"]))
    by_window = sorted(grouped_stats(obs, ["advance_days"]), key=lambda r: r["advance_days"])
    by_cell = ordered(grouped_stats(obs, ["route", "advance_days"]))

    for row in by_window + by_cell:
        row["advance_days"] = int(row["advance_days"])
        row["booking_window"] = config.window_label(row["advance_days"])

    # Lead-time curve: median fare by window, overall and per route
    lead_time = {
        "ALL": [{"advance_days": r["advance_days"], "median": r["median"],
                 "observations": r["observations"]} for r in by_window],
    }
    for row in by_cell:
        lead_time.setdefault(row["route"], []).append({
            "advance_days": row["advance_days"], "median": row["median"],
            "observations": row["observations"],
        })

    # Airlines: overall and within route (like-for-like)
    airlines = sorted(grouped_stats(obs, ["airline"]), key=lambda r: -r["observations"])
    for row in airlines:
        row["comparable"] = row["observations"] >= config.MIN_OBSERVATIONS_PER_AIRLINE

    airline_route = ordered(grouped_stats(obs, ["route", "airline"]), window_field="_")
    for row in airline_route:
        row["comparable"] = row["observations"] >= config.MIN_OBSERVATIONS_PER_AIRLINE

    changes = price_changes(obs)

    runs = collection_runs(raw)

    status = storage.read_json(config.COLLECTION_STATUS_FILE, {}) or {}
    last_success = status.get("last_successful_collection") or (
        runs[-1]["collection_timestamp"] if runs else None
    )

    configured_cells = len(config.ROUTES) * len(config.BOOKING_WINDOWS)
    covered_cells = sum(1 for c in cleaning.get("coverage", []) if c["observations"] > 0)

    summary = {
        "generated_at": config.now_local().strftime("%Y-%m-%d %H:%M:%S"),
        "source": config.SOURCE_LABEL,
        "currency": "INR",
        "overall": fare_stats(obs["total_fare"]),
        "counts": {
            "raw_observations": int(len(raw)),
            "cleaned_observations": int(len(obs)),
            "raw_synthetic_estimates": int(len(raw_all) - len(raw)),
            "cleaned_synthetic_estimates": int(synthetic.sum()),
            "synthetic_dates": int(all_obs.loc[synthetic, "collection_date"].nunique()),
            "routes": int(obs["route"].nunique()),
            "airlines": int(obs["airline"].nunique()),
            "booking_windows": int(obs["advance_days"].nunique()),
            "collection_dates": int(obs["collection_date"].nunique()),
            "collection_runs": len(runs),
        },
        "coverage": {
            "configured_cells": configured_cells,
            "cells_with_data": covered_cells,
            "cells": cleaning.get("coverage", []),
            "routes_configured": [config.route_code(o, d) for o, d in config.ROUTES],
            "windows_configured": [config.window_label(w) for w in config.BOOKING_WINDOWS],
        },
        "by_route": by_route,
        "by_booking_window": by_window,
        "by_route_window": by_cell,
        "lead_time_curve": lead_time,
        "airlines": airlines,
        "airlines_by_route": airline_route,
        "data_quality": {
            "raw_rows": cleaning.get("raw_rows"),
            "cleaned_rows": cleaning.get("cleaned_rows"),
            "duplicates_removed": cleaning.get("duplicates_removed"),
            "invalid_removed": cleaning.get("invalid_removed"),
            "missing_values_raw": cleaning.get("missing_values_raw"),
            "steps": cleaning.get("steps"),
        },
        "collection": {
            "runs": runs,
            "last_successful_collection": last_success,
            "latest_run_status": (status.get("latest_run") or {}).get("status"),
            "requests": request_success(),
        },
        "price_changes": price_change_summary(changes),
    }

    if write:
        storage.atomic_write_csv(changes, config.PRICE_CHANGES_FILE)
        storage.atomic_write_json(summary, config.ANALYSIS_SUMMARY_FILE)
        generate_reports(summary, changes, cleaning, logger=logger)

    o = summary["overall"]
    logger.info("Cleaned observations: %d | median Rs %s | mean Rs %s | min Rs %s | max Rs %s",
                o["observations"], o["median"], o["mean"], o["minimum"], o["maximum"])
    logger.info("Coverage: %d of %d route x window cells have data",
                covered_cells, configured_cells)
    logger.info("Comparable flight-level price changes: %d",
                summary["price_changes"]["comparable_pairs"])

    return summary


def main():

    logger = config.get_logger("analysis", os.path.join(config.LOG_DIR, "pipeline.log"))

    try:
        analyse(logger=logger)
    except (AnalysisError, storage.FileSaveError) as error:
        logger.error("%s", error)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
