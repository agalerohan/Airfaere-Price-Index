"""
Fill missing dates with clearly labelled SYNTHETIC estimates.

Real collections did not happen every day, so the daily index has gaps.
This module adds one estimate row per missing (date, route, booking
window) between SYNTHETIC_FILL_START and SYNTHETIC_FILL_END so that a
separate, clearly labelled *reference* index can be drawn as a
continuous line. The real-only index never uses these rows.

Synthetic rows are NOT airfare observations. They are never collected,
never come from SerpApi and must never be presented as actual prices.

Method (per route x booking window cell):
 1. Reference points = dates whose valid real observations reach
    config.MIN_OBSERVATIONS_PER_CELL; value = median real total_fare.
 2. A date with any valid real observation for the cell is left alone.
 3. A missing date between two reference dates gets the straight-line
    (linear) interpolation of the two neighbouring medians.
 4. Before the first / after the last reference date the nearest
    median is carried flat (no trend). config.SYNTHETIC_MAX_NEAREST_DAYS
    limits how far (None = no limit). Days before the first real
    collection are marked "pre_collection_carry_backward".
 5. Anything further away is left missing and reported as a warning.
 No random variation is added, so reruns give identical results.
 Real fares are never changed. No flight number, airline, time, stops
 or base fare/taxes are invented: those fields stay blank.

Outputs
 * data/airfare_observations.csv   real rows unchanged + synthetic rows
 * reports/data_gap_report.csv     every date x route x window and how
                                   it was filled (or why not)
 The cleaning stage then copies the validated synthetic rows into
 data/cleaned_airfare_observations.csv.

Rerunning is idempotent: synthetic rows are recomputed from the real
data each time (stable IDs), so no duplicates appear, and an estimate is
removed automatically once a real collection covers that date.

Usage:  .venv\\Scripts\\python.exe analysis\\fill_missing_dates.py
        (fills, then rebuilds cleaned data and indexes; no SerpApi call)
"""

import glob
import hashlib
import os
import shutil
import sys
from datetime import date, datetime, timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd  # noqa: E402

import config  # noqa: E402
import storage  # noqa: E402
from analysis import clean_data  # noqa: E402


METHOD_VERSION = "fill_missing_dates-1.0"

REPORT_COLUMNS = [
    "date", "origin", "destination", "advance_days",
    "real_observation_count", "synthetic_observation_count",
    "estimation_method", "estimated_total_fare", "warning_or_status",
]

AUTO_BACKUP_DIR = os.path.join(PROJECT_ROOT, "backups", "auto")
AUTO_BACKUPS_KEPT = 5


class FillError(RuntimeError):
    """Gap filling failed validation; no file was changed."""


def _day(text):

    return datetime.strptime(text, "%Y-%m-%d").date()


def fill_range():

    """Inclusive (start, end); end defaults to today in India time."""

    start = _day(config.SYNTHETIC_FILL_START)
    end = _day(config.SYNTHETIC_FILL_END) if config.SYNTHETIC_FILL_END else config.now_local().date()

    return start, end


def synthetic_id(day, origin, destination, days):

    text = f"SYNTHETIC|{day}|{origin}|{destination}|{days}"

    return "SYN-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _fare_text(value):

    return f"{value:.2f}"


def synthetic_record(day, origin, destination, days, fare, method):

    return {
        "observation_id": synthetic_id(day, origin, destination, days),
        "run_id": "SYNTHETIC",
        "collection_date": day.isoformat(),      # the date the estimate stands for
        "collection_time": "",                   # never collected
        "collection_timezone": config.TIMEZONE_NAME,
        "airline": "",
        "origin": origin,
        "destination": destination,
        "travel_date": (day + timedelta(days=days)).isoformat(),
        "advance_days": str(days),
        "booking_window": config.window_label(days),
        "flight_number": "",
        "segment_flight_numbers": "",
        "aircraft": "",
        "departure_time": "",
        "arrival_time": "",
        "duration_minutes": "",
        "stops": "",
        "layover_airports": "",
        "base_fare": "",
        "taxes_and_fees": "",
        "total_fare": _fare_text(fare),
        "currency": "INR",
        "source": config.SYNTHETIC_SOURCE_LABEL,
        "result_group": method,                  # estimation method for synthetic rows
        "search_id": "",
        "collector_version": METHOD_VERSION,
        "schema_version": config.RAW_SCHEMA_VERSION,
        "data_type": storage.SYNTHETIC_DATA_TYPE,
        "is_synthetic": "True",
    }


# ============================================================
# ESTIMATION
# ============================================================

def valid_real_observations(raw):
    """Real rows that pass the normal cleaning rules."""

    real = raw[raw["data_type"] != storage.SYNTHETIC_DATA_TYPE]

    if real.empty:
        return pd.DataFrame(columns=storage.RAW_COLUMNS + ["route"])

    cleaned = clean_data.Cleaner(clean_data.normalise(real)).run()

    return cleaned[cleaned["currency"] == "INR"]


def estimate(real, start, end):
    """Return (synthetic records, gap report rows, warnings)."""

    counts = (
        real.groupby(["collection_date", "origin", "destination", "advance_days"])["total_fare"]
        .agg(["median", "count"])
    )

    records, report, warnings = [], [], []

    calendar = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    limit = config.SYNTHETIC_MAX_NEAREST_DAYS
    within = (lambda gap: True) if limit is None else (lambda gap: gap <= limit)

    # Days before the very first real collection are pre-collection
    # estimates: a flat copy of the first real value, never a trend.
    first_collection = min((_day(d) for d in real["collection_date"]), default=None)

    # Synthetic rows only on dates with NO real collection at all
    collection_days = {_day(d) for d in real["collection_date"]}

    for origin, destination in config.ROUTES:
        for days in config.BOOKING_WINDOWS:

            reference = {}
            present = {}

            for (day_text, o, d, w), row in counts.iterrows():
                if (o, d, int(w)) != (origin, destination, days):
                    continue
                present[_day(day_text)] = int(row["count"])
                if row["count"] >= config.MIN_OBSERVATIONS_PER_CELL:
                    reference[_day(day_text)] = float(row["median"])

            ref_days = sorted(reference)

            for day in calendar:

                entry = {
                    "date": day.isoformat(), "origin": origin, "destination": destination,
                    "advance_days": days, "real_observation_count": present.get(day, 0),
                    "synthetic_observation_count": 0, "estimation_method": "",
                    "estimated_total_fare": "", "warning_or_status": "",
                }

                if day in present:
                    entry["estimation_method"] = "none (real data)"
                    entry["warning_or_status"] = (
                        "real" if day in reference
                        else f"real but fewer than {config.MIN_OBSERVATIONS_PER_CELL} observations; not filled"
                    )
                    report.append(entry)
                    continue

                if config.SYNTHETIC_ONLY_UNCOLLECTED_DATES and day in collection_days:
                    entry["estimation_method"] = "none"
                    entry["warning_or_status"] = (
                        "collection date without data for this route/window; not filled "
                        "(synthetic data only on dates without a collection)"
                    )
                    report.append(entry)
                    continue

                before = [r for r in ref_days if r < day]
                after = [r for r in ref_days if r > day]
                fare, method = None, None

                if before and after:
                    left, right = before[-1], after[0]
                    share = (day - left).days / (right - left).days
                    fare = reference[left] + (reference[right] - reference[left]) * share
                    method = "linear_interpolation"
                elif before and within((day - before[-1]).days):
                    fare, method = reference[before[-1]], "nearest_carry_forward"
                elif after and within((after[0] - day).days):
                    fare, method = reference[after[0]], "nearest_carry_backward"
                    if first_collection and day < first_collection:
                        method = "pre_collection_carry_backward"

                if fare is None or fare <= 0:
                    reason = (
                        "no real reference for this route/window" if not ref_days
                        else f"nearest real reference more than {limit} days away; left missing"
                    )
                    entry["estimation_method"] = "none"
                    entry["warning_or_status"] = "WARNING: " + reason
                    warnings.append(f"{day} {config.route_code(origin, destination)} "
                                    f"{config.window_label(days)}: {reason}")
                    report.append(entry)
                    continue

                fare = round(fare, 2)
                records.append(synthetic_record(day, origin, destination, days, fare, method))

                entry.update(
                    synthetic_observation_count=1, estimation_method=method,
                    estimated_total_fare=_fare_text(fare),
                    warning_or_status=(
                        "pre-collection synthetic estimate (before real collection started; not live data)"
                        if method == "pre_collection_carry_backward"
                        else "synthetic estimate (not live data)"
                    ),
                )
                report.append(entry)

    return records, report, warnings


# ============================================================
# SAVE
# ============================================================

def backup_file(path):
    """Copy a file to backups/auto/ before it is replaced (keep 5)."""

    if not os.path.exists(path):
        return None

    os.makedirs(AUTO_BACKUP_DIR, exist_ok=True)

    name, ext = os.path.splitext(os.path.basename(path))
    stamp = config.now_local().strftime("%Y%m%d_%H%M%S")
    target = os.path.join(AUTO_BACKUP_DIR, f"{name}.{stamp}{ext}")

    shutil.copy2(path, target)

    old = sorted(glob.glob(os.path.join(AUTO_BACKUP_DIR, f"{name}.*{ext}")))
    for stale in old[:-AUTO_BACKUPS_KEPT]:
        try:
            os.remove(stale)
        except OSError:
            pass

    return target


def validate(original_real, new_raw, records, real_present):
    """Raise FillError unless the new raw table is safe to save."""

    new_real = new_raw[new_raw["data_type"] != storage.SYNTHETIC_DATA_TYPE].reset_index(drop=True)
    original_real = original_real.reset_index(drop=True)

    if len(new_real) != len(original_real):
        raise FillError("Real row count would change; nothing was saved.")

    for column in original_real.columns:
        if not new_real[column].astype(str).equals(original_real[column].astype(str)):
            raise FillError(f"Real column {column} would change; nothing was saved.")

    synthetic = new_raw[new_raw["data_type"] == storage.SYNTHETIC_DATA_TYPE]

    if not synthetic["observation_id"].is_unique:
        raise FillError("Duplicate synthetic IDs; nothing was saved.")

    if (pd.to_numeric(synthetic["total_fare"], errors="coerce").fillna(0) <= 0).any():
        raise FillError("A synthetic fare is not positive; nothing was saved.")

    if (synthetic["source"] != config.SYNTHETIC_SOURCE_LABEL).any() or \
            (synthetic["is_synthetic"] != "True").any():
        raise FillError("A synthetic row is not labelled synthetic; nothing was saved.")

    overlap = {
        (r["collection_date"], r["origin"], r["destination"], int(r["advance_days"]))
        for r in records
    } & real_present

    if overlap:
        raise FillError("A synthetic estimate would cover a date with real data; nothing was saved.")


def fill(write=True, logger=None):
    """Recompute synthetic rows. Returns a summary dict."""

    logger = logger or config.get_logger("fill")

    if not os.path.exists(config.RAW_FILE):
        raise FillError("Raw file not found; nothing to fill.")

    storage.migrate_raw_file()
    raw = storage.load_raw()[storage.RAW_COLUMNS]

    original_real = raw[raw["data_type"] != storage.SYNTHETIC_DATA_TYPE].copy()
    old_synthetic = raw[raw["data_type"] == storage.SYNTHETIC_DATA_TYPE]

    real = valid_real_observations(raw)

    start, end = fill_range()
    records, report, warnings = estimate(real, start, end)

    real_present = {
        (d, o, de, int(w)) for d, o, de, w in
        zip(real["collection_date"], real["origin"], real["destination"], real["advance_days"])
    }

    new_synthetic = pd.DataFrame(records, columns=storage.RAW_COLUMNS)
    new_raw = pd.concat([original_real, new_synthetic], ignore_index=True)[storage.RAW_COLUMNS]

    validate(original_real, new_raw, records, real_present)

    old_map = dict(zip(old_synthetic["observation_id"], old_synthetic["total_fare"]))
    new_map = dict(zip(new_synthetic["observation_id"], new_synthetic["total_fare"]))

    unchanged = sum(1 for k, v in new_map.items() if old_map.get(k) == v)
    added = sum(1 for k in new_map if k not in old_map)
    updated = sum(1 for k, v in new_map.items() if k in old_map and old_map[k] != v)
    removed = sum(1 for k in old_map if k not in new_map)

    changed = added or updated or removed

    if write:
        if changed:
            backup_file(config.RAW_FILE)
            storage.atomic_write_csv(new_raw, config.RAW_FILE)
        storage.atomic_write_csv(pd.DataFrame(report, columns=REPORT_COLUMNS), config.GAP_REPORT_FILE)

    real_dates = sorted({d for d, *_ in real_present})
    calendar_days = (end - start).days + 1

    summary = {
        "range": f"{start} to {end}",
        "calendar_days": calendar_days,
        "real_records_preserved": int(len(original_real)),
        "real_dates": len(real_dates),
        "synthetic_records": int(len(new_synthetic)),
        "synthetic_added": added,
        "synthetic_updated": updated,
        "synthetic_removed_now_real": removed,
        "duplicate_synthetic_rows_avoided": unchanged,
        "dates_with_synthetic": int(new_synthetic["collection_date"].nunique()),
        "routes_covered": int(new_synthetic["origin"].str.cat(new_synthetic["destination"], "-").nunique())
        if len(new_synthetic) else 0,
        "windows_covered": sorted(int(w) for w in new_synthetic["advance_days"].unique()),
        "remaining_gaps": len(warnings),
        "warnings": warnings,
        "validation_errors": 0,
        "file_changed": bool(changed),
    }

    log_summary(summary, logger)

    return summary


def log_summary(s, logger):

    logger.info("SYNTHETIC GAP FILLING (estimates, not live data) %s", s["range"])
    logger.info("Original real records preserved: %d", s["real_records_preserved"])
    logger.info("Dates with real data:            %d of %d", s["real_dates"], s["calendar_days"])
    logger.info("Synthetic records in raw file:   %d (added %d, updated %d, removed %d)",
                s["synthetic_records"], s["synthetic_added"], s["synthetic_updated"],
                s["synthetic_removed_now_real"])
    logger.info("Duplicate synthetic rows avoided: %d", s["duplicate_synthetic_rows_avoided"])
    logger.info("Dates with synthetic estimates:  %d", s["dates_with_synthetic"])
    logger.info("Routes covered: %d | windows covered: %s", s["routes_covered"], s["windows_covered"])
    logger.info("Remaining combinations without reference data: %d", s["remaining_gaps"])
    logger.info("Validation errors: %d", s["validation_errors"])


def main():

    logger = config.get_logger("fill", os.path.join(config.LOG_DIR, "pipeline.log"))

    try:
        fill(logger=logger)
    except (FillError, storage.FileSaveError, clean_data.CleaningError) as error:
        logger.error("%s", error)
        return 1

    # Rebuild cleaned data and indexes from stored data (no SerpApi call)
    import update_project

    code, _ = update_project.run_pipeline(skip_collection=True, logger=logger)

    return code


if __name__ == "__main__":
    sys.exit(main())
