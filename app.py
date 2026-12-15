"""
Airfare Price Index - Flask dashboard and JSON API.

Reads the files produced by the pipeline (update_project.py); it never
calculates the index itself and never calls SerpApi, so the dashboard
works on stored data even when the API is unavailable. It never reads
the SerpApi key, so no secret can reach a browser.

    .venv\\Scripts\\python.exe app.py      -> http://127.0.0.1:5000

API reference: docs/api_documentation.md
"""

import io
import math
import os
import threading
from datetime import datetime

import pandas as pd
import requests
from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

import config
import storage


app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False

DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 200
FREQUENCIES = ("daily", "weekly", "monthly")

DISCLAIMER = (
    "Academic prototype built from Google Flights data accessed through "
    "SerpApi for five domestic routes. It is not an official Consumer Price "
    "Index or a government-approved airfare index, and no official agency "
    "is connected to or consumes this API."
)

PIPELINE_HINT = (
    "Run: .venv\\Scripts\\python.exe update_project.py --skip-collection"
)


class ApiError(Exception):

    def __init__(self, message, status=503):

        super().__init__(message)
        self.message = message
        self.status = status


# ============================================================
# HELPERS
# ============================================================

def clean_value(value):
    """pandas/numpy values -> plain JSON values (NaN -> None)."""

    if value is None:
        return None

    if isinstance(value, float):
        return None if math.isnan(value) or math.isinf(value) else round(value, 2)

    if hasattr(value, "item"):
        return clean_value(value.item())

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return value


def records(df, columns=None):

    if columns:
        df = df[[c for c in columns if c in df.columns]]

    return [
        {key: clean_value(value) for key, value in row.items()}
        for row in df.to_dict("records")
    ]


def envelope(data, **meta):
    """Consistent response schema: {"data": ..., "meta": {...}}."""

    meta.setdefault("currency", "INR")
    meta.setdefault("source", config.SOURCE_LABEL)
    meta.setdefault("data_mode", "stored")

    return jsonify({"data": data, "meta": meta})


_cache = {}


def _cached(path, loader):

    if not os.path.exists(path):
        return None

    modified = os.path.getmtime(path)
    hit = _cache.get(path)

    if hit and hit[0] == modified:
        return hit[1]

    try:
        value = loader(path)
    except (OSError, ValueError, pd.errors.ParserError, pd.errors.EmptyDataError):
        raise ApiError(
            f"{os.path.basename(path)} could not be read (it may be open or "
            f"being written). {PIPELINE_HINT}"
        )

    _cache[path] = (modified, value)

    return value


SYNTHETIC_NOTICE = (
    "Synthetic values are estimates used to fill missing dates. "
    "They are not live airfare observations."
)

SERIES_CHOICES = ("real", "reference")


def load_index(frequency, series="real"):
    """Index rows of one series: 'real' (default, real SerpApi observations
    only) or 'reference' (includes synthetic gap-filling estimates)."""

    path = {
        "daily": config.DAILY_INDEX_FILE,
        "weekly": config.WEEKLY_INDEX_FILE,
        "monthly": config.MONTHLY_INDEX_FILE,
    }[frequency]

    df = _cached(path, lambda p: pd.read_csv(p, dtype={
        "period": str, "advance_days": str, "observation_count": "Int64",
        "days_with_data": "Int64", "cells_covered": "Int64", "cells_in_basket": "Int64",
        "synthetic_observation_count": "Int64", "synthetic_days": "Int64",
    }))

    if df is None or df.empty:
        raise ApiError(f"No {frequency} index file yet. {PIPELINE_HINT}")

    if "series" in df.columns:
        df = df[df["series"] == series]
    elif series != "real":
        df = df.iloc[0:0]

    return df


def parse_series():

    value = (arg("series", "real") or "real").lower()

    if value not in SERIES_CHOICES:
        raise ApiError("series must be real or reference.", 400)

    return value


def load_observations():

    df = _cached(config.CLEANED_FILE, lambda p: pd.read_csv(
        p, dtype={"collection_date": str, "flight_number": str, "collection_time": str,
                  "segment_flight_numbers": str, "travel_date": str, "data_type": str,
                  "is_synthetic": str, "airline": str},
    ))

    if df is None:
        raise ApiError(f"No cleaned observations yet. {PIPELINE_HINT}")

    return df


def load_json(path, required=True):

    data = _cached(path, lambda p: storage.read_json(p))

    if data is None and required:
        raise ApiError(f"{os.path.basename(path)} not found. {PIPELINE_HINT}")

    return data


def raw_row_count():

    def count(path):
        with open(path, encoding="utf-8") as handle:
            return max(sum(1 for _ in handle) - 1, 0)

    return _cached(config.RAW_FILE, count)


# ============================================================
# QUERY PARAMETERS
# ============================================================

def arg(name, default=None):

    value = request.args.get(name, default)

    return value.strip() if isinstance(value, str) else value


def parse_frequency():

    value = (arg("frequency", "daily") or "daily").lower()

    if value not in FREQUENCIES:
        raise ApiError("frequency must be daily, weekly or monthly.", 400)

    return value


def parse_route():

    value = (arg("route", "") or "").upper()

    if value in ("", "ALL"):
        return None

    routes = {config.route_code(o, d) for o, d in config.ROUTES}

    if value not in routes:
        raise ApiError(f"Unknown route '{value}'. Use one of: {', '.join(sorted(routes))}.", 400)

    return value


def parse_window():

    value = (arg("advance", "") or arg("window", "") or "").upper().replace("T+", "")

    if value in ("", "ALL"):
        return None

    if not value.isdigit() or int(value) not in config.BOOKING_WINDOWS:
        raise ApiError(
            f"Unknown booking window. Use one of: {', '.join(map(str, config.BOOKING_WINDOWS))}.", 400
        )

    return int(value)


def parse_date(name):

    value = arg(name)

    if not value:
        return None

    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ApiError(f"{name} must be a date in YYYY-MM-DD format.", 400)


def parse_int(name, default, minimum=1, maximum=None):

    value = arg(name, str(default))

    if not str(value).isdigit() or int(value) < minimum:
        raise ApiError(f"{name} must be a whole number >= {minimum}.", 400)

    value = int(value)

    return min(value, maximum) if maximum else value


# ============================================================
# INDEX SELECTION
# ============================================================

def select_series(df, route, window):

    if route and window is not None:
        index_type = "route_advance"
    elif route:
        index_type = "route"
    elif window is not None:
        index_type = "advance_window"
    else:
        index_type = "overall"

    mask = df["index_type"] == index_type

    mask &= df["route"] == (route or "ALL")
    mask &= df["booking_window"] == (config.window_label(window) if window is not None else "ALL")

    return df[mask].sort_values("period_start"), index_type


def date_filter(df, start, end, column="period_start"):

    if start:
        df = df[df["period_end" if column == "period_start" else column] >= start]

    if end:
        df = df[df[column] <= end]

    return df


INDEX_POINT_COLUMNS = [
    "period", "period_start", "period_end", "price_index", "representative_fare",
    "base_representative_fare", "change_from_base_pct", "change_from_previous_pct",
    "observation_count", "synthetic_observation_count", "synthetic_days", "synthetic_share",
    "cells_covered", "cells_in_basket", "coverage_ratio", "status",
]


def latest_valid(series):

    valid = series[series["price_index"].notna()]

    return None if valid.empty else valid.iloc[-1]


# ============================================================
# PAGE
# ============================================================

@app.route("/")
def dashboard():

    return render_template("index.html")


# ============================================================
# API
# ============================================================

@app.route("/api/filters")
def api_filters():

    try:
        obs = load_observations()
        airlines = sorted(a for a in obs["airline"].dropna().unique().tolist() if str(a).strip())
        dates = sorted(obs["collection_date"].unique().tolist())
    except ApiError:
        airlines, dates = [], []

    return envelope({
        "routes": [{"value": config.route_code(o, d), "label": f"{o} → {d}"} for o, d in config.ROUTES],
        "booking_windows": [{"value": w, "label": config.window_label(w)} for w in config.BOOKING_WINDOWS],
        "airlines": airlines,
        "frequencies": list(FREQUENCIES),
        "collection_dates": dates,
    })


@app.route("/api/summary")
def api_summary():

    daily = load_index("daily")
    meta = load_json(config.INDEX_METADATA_FILE)
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE, required=False) or {}
    status = load_json(config.COLLECTION_STATUS_FILE, required=False) or {}

    overall, _ = select_series(daily, None, None)
    latest = latest_valid(overall)

    counts = analysis.get("counts", {})
    collection = analysis.get("collection", {})
    latest_run = status.get("latest_run") or {}

    return envelope({
        "latest_index": clean_value(latest["price_index"]) if latest is not None else None,
        "latest_period": latest["period"] if latest is not None else None,
        "latest_status": latest["status"] if latest is not None else "insufficient_data",
        "latest_representative_fare": clean_value(latest["representative_fare"]) if latest is not None else None,
        "base_index": 100,
        "base_period": meta.get("base_date"),
        "base_representative_fare": clean_value(latest["base_representative_fare"]) if latest is not None else None,
        "change_from_base_pct": clean_value(latest["change_from_base_pct"]) if latest is not None else None,
        "change_from_previous_pct": clean_value(latest["change_from_previous_pct"]) if latest is not None else None,
        "raw_observations": raw_row_count(),
        "cleaned_observations": counts.get("cleaned_observations"),
        "real_records": counts.get("cleaned_observations"),
        "synthetic_records": counts.get("cleaned_synthetic_estimates", 0),
        "synthetic_dates": counts.get("synthetic_dates", 0),
        "synthetic_notice": SYNTHETIC_NOTICE,
        "routes": len(config.ROUTES),
        "booking_windows": [config.window_label(w) for w in config.BOOKING_WINDOWS],
        "collection_dates": counts.get("collection_dates"),
        "last_successful_collection": status.get("last_newly_stored_observation")
        or status.get("last_successful_collection")
        or collection.get("last_successful_collection"),
        "last_newly_stored_observation": status.get("last_newly_stored_observation")
        or status.get("last_successful_collection")
        or collection.get("last_successful_collection"),
        "last_successful_search": status.get("last_successful_search")
        or latest_run.get("started_at"),
        "last_successful_search_with_flights": status.get("last_successful_search_with_flights"),
        "last_failed_search": status.get("last_failed_search"),
        "latest_collection_status": latest_run.get("status"),
        "latest_collection_run": latest_run.get("started_at"),
        "observations_saved_latest_run": latest_run.get("observations_saved", 0),
        "duplicates_skipped_latest_run": latest_run.get("duplicates_skipped", 0),
        "successful_searches_latest_run": latest_run.get("successful_requests", 0),
        "failed_searches_latest_run": latest_run.get("failed_requests", 0),
        "collection_action_needed": status.get("action_needed"),
        "collection_schedule": f"every day at {config.COLLECTION_SCHEDULE_TIME} IST",
        "index_calculated_at": meta.get("calculated_at"),
        "methodology_version": meta.get("methodology_version"),
        "disclaimer": DISCLAIMER,
    }, note="Values come from stored CSV files produced by the pipeline; they are not live prices.")


def _index_response(frequency):

    route, window = parse_route(), parse_window()
    start, end = parse_date("start"), parse_date("end")
    series_name = parse_series()

    df = load_index(frequency, series_name)
    series, index_type = select_series(df, route, window)
    series = date_filter(series, start, end)

    meta = load_json(config.INDEX_METADATA_FILE)

    return envelope(
        records(series, INDEX_POINT_COLUMNS),
        series=series_name,
        series_label=(meta.get("series") or {}).get(series_name, series_name),
        synthetic_notice=SYNTHETIC_NOTICE if series_name == "reference" else None,
        first_real_collection=meta.get("first_real_collection"),
        frequency=frequency,
        index_type=index_type,
        route=route or "ALL",
        booking_window=config.window_label(window) if window is not None else "ALL",
        base_period=meta["base_periods"][frequency],
        base_index=100,
        message=None if len(series) else "Insufficient data for this selection.",
    )


@app.route("/api/index-trend")
def api_index_trend():

    return _index_response(parse_frequency())


@app.route("/api/index/<frequency>")
def api_index_frequency(frequency):

    if frequency not in FREQUENCIES:
        raise ApiError("frequency must be daily, weekly or monthly.", 404)

    return _index_response(frequency)


def _latest_rows(df, index_type, extra_mask=None):
    """Rows of one index type for the latest period that has an overall value."""

    overall = latest_valid(select_series(df, None, None)[0])

    if overall is None:
        return None, df.iloc[0:0]

    rows = df[(df["index_type"] == index_type) & (df["period"] == overall["period"])]

    if extra_mask is not None:
        rows = rows[extra_mask(rows)]

    return overall["period"], rows


@app.route("/api/route-index")
def api_route_index():

    frequency = parse_frequency()
    window = parse_window()
    df = load_index(frequency)

    if window is None:
        period, rows = _latest_rows(df, "route")
    else:
        label = config.window_label(window)
        period, rows = _latest_rows(df, "route_advance", lambda r: r["booking_window"] == label)

    return envelope(
        records(rows, ["route", "booking_window"] + INDEX_POINT_COLUMNS),
        frequency=frequency, period=period,
        booking_window=config.window_label(window) if window is not None else "ALL",
    )


@app.route("/api/advance-index")
def api_advance_index():

    frequency = parse_frequency()
    route = parse_route()
    df = load_index(frequency)

    if route is None:
        period, rows = _latest_rows(df, "advance_window")
    else:
        period, rows = _latest_rows(df, "route_advance", lambda r: r["route"] == route)

    present = set(rows["booking_window"])
    data = records(rows, ["route", "booking_window", "advance_days"] + INDEX_POINT_COLUMNS)

    for window in config.BOOKING_WINDOWS:
        label = config.window_label(window)
        if label not in present:
            data.append({"route": route or "ALL", "booking_window": label,
                         "advance_days": str(window), "price_index": None,
                         "status": "no_data"})

    data.sort(key=lambda r: int(str(r["advance_days"]).replace("ALL", "0")))

    return envelope(data, frequency=frequency, period=period, route=route or "ALL")


@app.route("/api/route-advance-index")
def api_route_advance_index():

    frequency = parse_frequency()
    df = load_index(frequency)

    period, rows = _latest_rows(df, "route_advance")

    lookup = {(r["route"], r["booking_window"]): r for r in records(rows)}

    matrix = []

    for origin, destination in config.ROUTES:
        code = config.route_code(origin, destination)
        cells = []
        for window in config.BOOKING_WINDOWS:
            cell = lookup.get((code, config.window_label(window)), {})
            cells.append({
                "booking_window": config.window_label(window),
                "price_index": cell.get("price_index"),
                "representative_fare": cell.get("representative_fare"),
                "observation_count": cell.get("observation_count"),
                "status": cell.get("status", "no_data"),
            })
        matrix.append({"route": code, "cells": cells})

    return envelope(matrix, frequency=frequency, period=period,
                    windows=[config.window_label(w) for w in config.BOOKING_WINDOWS])


@app.route("/api/lead-time")
def api_lead_time():

    route = parse_route()
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE)

    curve = analysis.get("lead_time_curve", {}).get(route or "ALL", [])
    measured = {row["advance_days"] for row in curve}

    data = [dict(row, booking_window=config.window_label(row["advance_days"])) for row in curve]
    data += [{"advance_days": w, "booking_window": config.window_label(w), "median": None,
              "observations": 0} for w in config.BOOKING_WINDOWS if w not in measured]

    return envelope(sorted(data, key=lambda r: r["advance_days"]), route=route or "ALL",
                    statistic="median total fare over all collection dates")


@app.route("/api/route-summary")
def api_route_summary():

    analysis = load_json(config.ANALYSIS_SUMMARY_FILE)

    return envelope({
        "by_route": analysis.get("by_route", []),
        "by_route_window": analysis.get("by_route_window", []),
    }, statistic="fare statistics over all collection dates (individual flight fares)")


@app.route("/api/airline-summary")
def api_airline_summary():

    route = parse_route()
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE)

    if route:
        rows = [r for r in analysis.get("airlines_by_route", []) if r["route"] == route]
        note = f"Airlines compared within {route} only."
    else:
        rows = analysis.get("airlines", [])
        note = ("All routes combined: airline averages mix routes with different "
                "fare levels. Choose a route for a like-for-like comparison.")

    return envelope(rows, route=route or "ALL", note=note,
                    min_observations=config.MIN_OBSERVATIONS_PER_AIRLINE)


@app.route("/api/data-quality")
def api_data_quality():

    report = load_json(config.CLEANING_REPORT_FILE)
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE, required=False) or {}

    return envelope({
        "raw_rows": report.get("raw_rows"),
        "cleaned_rows": report.get("cleaned_rows"),
        "duplicates_removed": report.get("duplicates_removed"),
        "invalid_removed": report.get("invalid_removed"),
        "steps": report.get("steps"),
        "missing_values_raw": report.get("missing_values_raw"),
        "missing_values_cleaned": report.get("missing_values_cleaned"),
        "coverage": report.get("coverage"),
        "dedup_rule": report.get("dedup_rule"),
        "base_fare_and_taxes": report.get("base_fare_and_taxes"),
        "collection_runs": analysis.get("collection", {}).get("runs", []),
    }, generated_at=report.get("generated_at"))


@app.route("/api/collection-status")
def api_collection_status():

    status = load_json(config.COLLECTION_STATUS_FILE, required=False) or {}
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE, required=False) or {}
    collection = analysis.get("collection", {})

    recent = []

    if os.path.exists(config.COLLECTION_LOG_FILE):
        log = storage.read_csv_text(config.COLLECTION_LOG_FILE)
        recent = records(log.tail(50))

    return envelope({
        "last_successful_collection": status.get("last_newly_stored_observation")
        or status.get("last_successful_collection")
        or collection.get("last_successful_collection"),
        "last_successful_search": status.get("last_successful_search"),
        "last_successful_search_with_flights": status.get("last_successful_search_with_flights"),
        "last_newly_stored_observation": status.get("last_newly_stored_observation")
        or status.get("last_successful_collection"),
        "last_failed_search": status.get("last_failed_search"),
        "latest_run": status.get("latest_run"),
        "request_statistics": collection.get("requests"),
        "recent_requests": recent,
        "runs_from_stored_data": collection.get("runs", []),
        "schedule": f"Every day at {config.COLLECTION_SCHEDULE_TIME} IST via Windows Task "
                    "Scheduler (see docs/setup_windows.md); not a continuous real-time feed.",
    })


@app.route("/api/price-changes")
def api_price_changes():

    route = parse_route()
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE)
    summary = analysis.get("price_changes", {})

    changes = _cached(config.PRICE_CHANGES_FILE, lambda p: pd.read_csv(p))
    rows = []

    if changes is not None and not changes.empty:
        selected = changes if route is None else changes[changes["route"] == route]
        selected = selected.reindex(selected["percentage_change"].abs().sort_values(ascending=False).index)
        rows = records(selected.head(parse_int("limit", 20, maximum=200)))

    return envelope({"summary": summary, "largest_changes": rows}, route=route or "ALL",
                    message=None if rows else "Insufficient comparable data.")


def filtered_observations():

    obs = load_observations()

    route, window = parse_route(), parse_window()
    airline = arg("airline")
    query = (arg("q") or arg("search") or "").lower()
    start, end = parse_date("date_from"), parse_date("date_to")
    data_type = (arg("data_type", "ALL") or "ALL").upper()

    if data_type not in ("ALL", "REAL", "SYNTHETIC"):
        raise ApiError("data_type must be ALL, REAL or SYNTHETIC.", 400)

    if "data_type" in obs.columns and data_type != "ALL":
        wanted = "SYNTHETIC_INTERPOLATED" if data_type == "SYNTHETIC" else "REAL_SERPAPI"
        obs = obs[obs["data_type"] == wanted]

    if route:
        obs = obs[obs["route"] == route]
    if window is not None:
        obs = obs[obs["advance_days"] == window]
    if airline and airline.upper() != "ALL":
        obs = obs[obs["airline"] == airline]
    if start:
        obs = obs[obs["collection_date"] >= start]
    if end:
        obs = obs[obs["collection_date"] <= end]
    if query:
        text = (obs["airline"].fillna("") + " " + obs["flight_number"].fillna("") + " "
                + obs["route"] + " " + obs["travel_date"] + " " + obs["aircraft"].fillna(""))
        obs = obs[text.str.lower().str.contains(query, regex=False)]

    return obs.sort_values(["collection_date", "collection_time", "route", "advance_days", "total_fare"],
                           ascending=[False, False, True, True, True])


OBSERVATION_COLUMNS = [
    "observation_id", "collection_date", "collection_time", "route", "origin", "destination",
    "airline", "flight_number", "aircraft", "travel_date", "advance_days", "booking_window",
    "departure_time", "arrival_time", "duration_minutes", "stops", "total_fare", "currency", "source",
    "data_type", "is_synthetic", "result_group",
]


@app.route("/api/observations")
def api_observations():

    obs = filtered_observations()

    page_size = parse_int("page_size", DEFAULT_PAGE_SIZE, maximum=MAX_PAGE_SIZE)
    total = len(obs)
    pages = max(1, math.ceil(total / page_size))
    page = min(parse_int("page", 1), pages)

    rows = obs.iloc[(page - 1) * page_size: page * page_size]

    return envelope(records(rows, OBSERVATION_COLUMNS), page=page, page_size=page_size,
                    pages=pages, total=int(total),
                    message=None if total else "No observations match these filters.")


def csv_response(df_or_csv_text, filename):
    if isinstance(df_or_csv_text, pd.DataFrame):
        buf = io.StringIO()
        df_or_csv_text.to_csv(buf, index=False)
        csv_text = buf.getvalue()
    else:
        csv_text = str(df_or_csv_text)

    if not csv_text.startswith("\ufeff"):
        csv_text = "\ufeff" + csv_text

    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.route("/api/observations.csv")
def api_observations_csv():
    obs = filtered_observations()
    cols = [c for c in OBSERVATION_COLUMNS if c in obs.columns]
    return csv_response(obs[cols], "airfare_observations_filtered.csv")


@app.route("/api/route-summary.csv")
def api_route_summary_csv():
    route = parse_route()
    report_file = os.path.join(config.REPORTS_DIR, "route_summary_report.csv")
    if os.path.exists(report_file):
        df = pd.read_csv(report_file)
        if route:
            df = df[df["route"] == route]
        return csv_response(df, f"airfare_route_summary_{route or 'all'}.csv")

    analysis = load_json(config.ANALYSIS_SUMMARY_FILE, required=False) or {}
    rows = analysis.get("by_route", [])
    if route:
        rows = [r for r in rows if r.get("route") == route]
    cols = ["route", "observations", "median", "mean", "minimum", "maximum", "std_dev"]
    return csv_response(pd.DataFrame(rows, columns=cols), f"airfare_route_summary_{route or 'all'}.csv")


@app.route("/api/airline-summary.csv")
def api_airline_summary_csv():
    route = parse_route()
    analysis = load_json(config.ANALYSIS_SUMMARY_FILE, required=False) or {}
    if route:
        rows = [r for r in analysis.get("airlines_by_route", []) if r["route"] == route]
    else:
        rows = analysis.get("airlines", [])
    cols = ["airline", "observations", "median", "mean", "minimum", "maximum", "comparable"]
    return csv_response(pd.DataFrame(rows, columns=cols), f"airfare_airline_summary_{route or 'all'}.csv")


@app.route("/api/price-changes.csv")
def api_price_changes_csv():
    route = parse_route()
    cols = [
        "route", "flight_key", "travel_date", "earlier_collection_date",
        "later_collection_date", "earlier_fare", "later_fare",
        "fare_change", "percentage_change"
    ]
    changes = _cached(config.PRICE_CHANGES_FILE, lambda p: pd.read_csv(p))
    if changes is None or changes.empty:
        return csv_response(pd.DataFrame(columns=cols), f"airfare_price_changes_{route or 'all'}.csv")

    if route:
        changes = changes[changes["route"] == route]
    return csv_response(changes, f"airfare_price_changes_{route or 'all'}.csv")


@app.route("/api/lead-time.csv")
def api_lead_time_csv():
    route = parse_route()
    report_file = os.path.join(config.REPORTS_DIR, "lead_time_booking_curve_report.csv")
    if os.path.exists(report_file) and not route:
        return csv_response(pd.read_csv(report_file), "airfare_lead_time_curve_all.csv")

    analysis = load_json(config.ANALYSIS_SUMMARY_FILE, required=False) or {}
    curve = analysis.get("lead_time_curve", {}).get(route or "ALL", [])
    data = [dict(r, booking_window=config.window_label(r["advance_days"])) for r in curve]
    cols = ["advance_days", "booking_window", "median", "observations"]
    return csv_response(pd.DataFrame(data, columns=cols), f"airfare_lead_time_curve_{route or 'all'}.csv")


@app.route("/api/dgca-weights.csv")
def api_dgca_weights_csv():
    report = load_json(config.BACKTEST_REPORT_FILE, required=False) or {}
    routes = report.get("route_selection", {}).get("routes", [])
    city_pairs = {
        "DEL-BOM": ("Delhi", "Mumbai"),
        "DEL-BLR": ("Delhi", "Bengaluru"),
        "BOM-BLR": ("Mumbai", "Bengaluru"),
        "DEL-CCU": ("Delhi", "Kolkata"),
        "BLR-HYD": ("Bengaluru", "Hyderabad"),
    }
    cols = [
        "route", "origin_city", "destination_city",
        "passengers_2025", "basket_share_pct", "source_agency", "reference_year"
    ]
    rows = []
    for r in routes:
        orig, dest = city_pairs.get(r["route"], ("", ""))
        rows.append({
            "route": r["route"],
            "origin_city": orig,
            "destination_city": dest,
            "passengers_2025": r.get("passengers"),
            "basket_share_pct": round(r.get("basket_share", 0) * 100, 2),
            "source_agency": "DGCA",
            "reference_year": "2025",
        })
    return csv_response(pd.DataFrame(rows, columns=cols), "dgca_route_traffic_weights_2025.csv")


@app.route("/api/weighted-index.csv")
def api_weighted_index_csv():
    weighted_file = os.path.join(config.DATA_DIR, "weighted_prototype_index.csv")
    cols = ["period", "price_index", "status", "change_from_base_pct", "change_from_previous_pct", "weighting", "label"]
    if os.path.exists(weighted_file):
        df = pd.read_csv(weighted_file)
        return csv_response(df, "airfare_dgca_weighted_index.csv")
    return csv_response(pd.DataFrame(columns=cols), "airfare_dgca_weighted_index.csv")



@app.route("/api/index-series.csv")
def api_index_series_csv():
    frequency = parse_frequency()
    route = parse_route()
    window = parse_window()
    start = parse_date("start")
    end = parse_date("end")
    series_mode = (arg("series") or "real").lower()

    if series_mode == "weighted":
        weighted_file = os.path.join(config.DATA_DIR, "weighted_prototype_index.csv")
        if os.path.exists(weighted_file):
            df = pd.read_csv(weighted_file)
            return csv_response(df, "airfare_dgca_weighted_index.csv")
        cols = ["period", "price_index", "status", "change_from_base_pct", "change_from_previous_pct", "weighting", "label"]
        return csv_response(pd.DataFrame(columns=cols), "airfare_dgca_weighted_index.csv")

    series_name = parse_series()
    df = load_index(frequency, series_name)
    series, _ = select_series(df, route, window)
    series = date_filter(series, start, end)
    cols = [c for c in INDEX_POINT_COLUMNS if c in series.columns]
    return csv_response(series[cols], f"airfare_index_{frequency}_{route or 'all'}.csv")




@app.route("/api/methodology")
def api_methodology():

    meta = load_json(config.INDEX_METADATA_FILE)
    backtest = load_json(config.BACKTEST_REPORT_FILE, required=False) or {}

    return envelope({
        **meta,
        "update_frequency": (
            f"Automatic collection every day at {config.COLLECTION_SCHEDULE_TIME} IST "
            "(Windows Task Scheduler; runs only when the computer is on). Not a "
            "continuous real-time feed."
        ),
        "limitations": [
            "Five routes and five booking windows only - a limited sample, not the national market.",
            "Unweighted: no credible route weights are configured.",
            "Google Flights shows the fares it finds at search time; it is not a record of tickets sold.",
            "Only total fares are available; base fare and taxes are not separated.",
            "Collections are irregular (not every day), so daily values exist only for collection dates.",
            "T+45 has no data in the base period, so it is outside the index basket until rebased.",
        ],
        "dgca": {
            "route_selection": backtest.get("route_selection", {}).get("status", "pending"),
            "backtesting": backtest.get("backtesting", {}).get("status", "pending"),
        },
        "disclaimer": DISCLAIMER,
    })


@app.route("/api/backtest")
def api_backtest():

    report = load_json(config.BACKTEST_REPORT_FILE, required=False)

    if report is None:
        report = {"backtesting": {"status": "pending"}, "route_selection": {"status": "pending"}}

    return envelope(report)


@app.route("/api/dgca-summary")
def api_dgca_summary():

    report = load_json(config.BACKTEST_REPORT_FILE, required=False) or {}
    traffic = report.get("route_selection", {})
    weighted = report.get("weighted_prototype_index", {})

    weighted_file = os.path.join(config.DATA_DIR, "weighted_prototype_index.csv")
    points = []
    if os.path.exists(weighted_file):
        df = _cached(weighted_file, lambda p: pd.read_csv(p))
        if df is not None and not df.empty:
            points = records(df)

    return envelope({
        "status": traffic.get("status", "pending"),
        "sources": traffic.get("sources", []),
        "periods": traffic.get("periods", []),
        "reference_year": "2025",
        "routes": traffic.get("routes", []),
        "weighted_prototype_index": weighted,
        "weighted_series": points,
    })


# ============================================================
# ON-DEMAND COLLECTION ("Collect latest fares" button)
# ============================================================
# Runs the normal pipeline (update_project.run_pipeline) in a background
# thread. Uses SerpApi quota, so it only accepts requests from this
# computer and asks for confirmation in the browser first. The pipeline
# lock prevents it from overlapping the 12:00 scheduled task.

LOCAL_ADDRESSES = {"127.0.0.1", "::1", "localhost"}

_collect_lock = threading.Lock()
_collect_job = {"state": "idle"}


def require_local():

    if request.remote_addr not in LOCAL_ADDRESSES:
        raise ApiError("Collection can only be started from this computer.", 403)


def searches_needed():

    return min(len(config.ROUTES) * len(config.BOOKING_WINDOWS), config.MAX_REQUESTS_PER_RUN)


def _run_collection_job():

    import update_project

    try:
        code, results = update_project.run_pipeline(
            logger=config.get_logger("pipeline", os.path.join(config.LOG_DIR, "pipeline.log"))
        )
        error = None
    except Exception as exc:  # never leave the job stuck in "running"
        app.logger.exception("On-demand collection failed")
        code, results, error = 1, [], f"{type(exc).__name__}"

    status = storage.read_json(config.COLLECTION_STATUS_FILE, {}) or {}
    latest = status.get("latest_run") or {}

    with _collect_lock:
        _collect_job.update({
            "state": "finished",
            "finished_at": config.now_local().strftime("%Y-%m-%d %H:%M:%S"),
            "exit_code": code,
            "outcome": {0: "success", 2: "partial"}.get(code, "failed"),
            "stages": [{"stage": n, "status": st, "detail": config.redact(d)} for n, st, d in results],
            "collection_status": latest.get("status"),
            "observations_saved": latest.get("observations_saved"),
            "duplicates_skipped": latest.get("duplicates_skipped"),
            "messages": [config.redact(m) for m in latest.get("messages") or []],
            "successful_requests": latest.get("successful_requests"),
            "requests_planned": latest.get("requests_planned"),
            "action_needed": status.get("action_needed"),
            "error": error,
        })


@app.route("/api/collect/quota")
def api_collect_quota():

    require_local()

    from collectors import serpapi_collector

    try:
        key = config.get_serpapi_key()
    except config.MissingApiKeyError as error:
        raise ApiError(str(error), 503)

    try:
        left = serpapi_collector.check_quota(requests.Session(), key)
    except serpapi_collector.SerpApiRequestError as error:
        raise ApiError(error.message, 503)

    return envelope({
        "searches_left": left,
        "searches_needed": searches_needed(),
        "enough": None if left is None else left >= searches_needed(),
        "schedule": f"every day at {config.COLLECTION_SCHEDULE_TIME} IST",
    })


@app.route("/api/collect", methods=["POST"])
def api_collect_start():

    require_local()

    if request.headers.get("X-Requested-With") != "airfare-dashboard":
        raise ApiError("Missing dashboard header.", 400)

    import update_project

    with _collect_lock:
        if _collect_job.get("state") == "running" or update_project.pipeline_running():
            raise ApiError("An update is already running. Wait for it to finish.", 409)

        _collect_job.clear()
        _collect_job.update({
            "state": "running",
            "started_at": config.now_local().strftime("%Y-%m-%d %H:%M:%S"),
        })

    threading.Thread(target=_run_collection_job, daemon=True).start()

    return envelope(dict(_collect_job)), 202


@app.route("/api/collect/status")
def api_collect_status():

    with _collect_lock:
        return envelope(dict(_collect_job))


# ============================================================
# ERRORS AND HEADERS
# ============================================================

@app.errorhandler(ApiError)
def handle_api_error(error):

    return jsonify({"error": {"message": error.message, "status": error.status}}), error.status


@app.errorhandler(404)
def handle_not_found(error):

    if request.path.startswith("/api/"):
        return jsonify({"error": {"message": "API endpoint not found.", "status": 404}}), 404

    return "Page not found.", 404


@app.errorhandler(Exception)
def handle_unexpected(error):

    if isinstance(error, HTTPException):
        return error

    app.logger.exception("Unexpected error while serving %s", request.path)

    return jsonify({"error": {"message": "Unexpected server error. See the server console.",
                              "status": 500}}), 500


@app.after_request
def add_headers(response):

    response.headers["X-Content-Type-Options"] = "nosniff"

    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"

    return response


if __name__ == "__main__":

    print("Airfare Price Index dashboard: http://127.0.0.1:5000  (CTRL+C to stop)")
    app.run(host="127.0.0.1", port=5000, debug=False)
