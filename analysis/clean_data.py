"""
Cleaning and validation of the raw airfare observations.

Input : data/airfare_observations.csv           (raw, never modified here)
Output: data/cleaned_airfare_observations.csv   (valid observations)
        data/rejected_observations.csv          (every removed row + reason)
        data/cleaning_report.json               (counts per step, coverage)

The cleaned file is rebuilt from the full raw file every time, so the
result depends only on the raw data: running the script twice on the
same raw file gives exactly the same output (idempotent). A failed
collection never removes stored observations because the raw file is
append-only.

Rules (in order; the counts of every step are in the report):
 1. required columns must exist
 2. text normalised (trimmed; codes and currency upper-case)
 3. critical fields must be present
 4. dates/times must parse; T+n must equal travel_date - collection_date
 5. fares must be numeric and > 0 (never filled in or guessed)
 6. currency must be in config.ACCEPTED_CURRENCIES (never converted)
 7. route must be in the configured basket; window must be configured
 8. departure date must equal the travel date
 9. duplicates removed:
      a. same observation_id (the same stored row twice)
      b. same-day snapshot: same collection date, route, travel date,
         flight (all segment numbers), departure/arrival time, stops,
         fare and currency. The earliest is kept. The same flight seen
         on a different day, or at a different fare, is kept.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd  # noqa: E402

import config  # noqa: E402
import storage  # noqa: E402


REQUIRED_COLUMNS = [
    "collection_date",
    "collection_time",
    "airline",
    "origin",
    "destination",
    "travel_date",
    "advance_days",
    "total_fare",
    "currency",
    "source",
]

CRITICAL_FIELDS = REQUIRED_COLUMNS

SNAPSHOT_KEY = [
    "collection_date",
    "origin",
    "destination",
    "travel_date",
    "flight_key",
    "departure_time",
    "arrival_time",
    "stops",
    "total_fare",
    "currency",
]

CLEANED_EXTRA_COLUMNS = ["route", "collection_timestamp"]


class CleaningError(RuntimeError):
    """The raw data cannot be cleaned; outputs were not changed."""


# ============================================================
# CLEANING STEPS
# ============================================================

def normalise(df):

    df = df.copy()

    for column in df.columns:
        df[column] = df[column].astype(str).str.strip()
        df.loc[df[column].str.lower().isin(["nan", "none", "null"]), column] = ""

    for column in ["origin", "destination", "currency"]:
        df[column] = df[column].str.upper()

    df["airline"] = df["airline"].str.replace(r"\s+", " ", regex=True)

    df["source"] = df["source"].replace(
        {label: config.SOURCE_LABEL for label in config.LEGACY_SOURCE_LABELS}
    )
    df["source"] = df["source"].str.replace(
        r"Synthetic Interpolation.*?Not Live Data",
        config.SYNTHETIC_SOURCE_LABEL,
        regex=True,
    )

    # Fares sometimes arrive as "6,425" or "Rs 6425"
    df["total_fare"] = (
        df["total_fare"].str.replace(",", "", regex=False)
        .str.replace(r"^(INR|RS\.?|₹)\s*", "", case=False, regex=True)
    )

    df["flight_key"] = df["segment_flight_numbers"].where(
        df["segment_flight_numbers"] != "", df["flight_number"]
    )

    return df


class Cleaner:

    def __init__(self, raw):

        self.df = raw
        self.steps = []
        self.rejected = []

    def drop(self, mask, step, reason):
        """Remove rows where mask is True and record them."""

        mask = mask.fillna(True) if hasattr(mask, "fillna") else mask
        before = len(self.df)

        removed = self.df[mask].copy()

        if not removed.empty:
            removed["rejection_step"] = step
            removed["rejection_reason"] = reason
            self.rejected.append(removed)

        self.df = self.df[~mask].copy()

        self.steps.append({
            "step": step,
            "rule": reason,
            "rows_before": before,
            "removed": int(before - len(self.df)),
            "rows_after": int(len(self.df)),
        })

    def run(self):

        df = self.df

        # --- provenance --------------------------------------------
        # Synthetic estimates must carry the synthetic label and source;
        # real rows must never carry the synthetic source.
        synthetic = df["data_type"] == storage.SYNTHETIC_DATA_TYPE
        bad = ~df["data_type"].isin([storage.REAL_DATA_TYPE, storage.SYNTHETIC_DATA_TYPE])
        bad |= synthetic & (df["source"] != config.SYNTHETIC_SOURCE_LABEL)
        bad |= ~synthetic & (df["source"] == config.SYNTHETIC_SOURCE_LABEL)
        self.drop(bad, "invalid_provenance",
                  "data_type/source do not match (real vs synthetic)")

        # --- critical fields -------------------------------------
        # Synthetic rows have no airline or collection time (they are
        # estimates, not observed flights), so those two are required
        # for real rows only.
        df = self.df
        synthetic = df["data_type"] == storage.SYNTHETIC_DATA_TYPE
        missing = pd.Series(False, index=df.index)
        for column in CRITICAL_FIELDS:
            empty = df[column] == ""
            if column in ("airline", "collection_time"):
                empty &= ~synthetic
            missing |= empty
        self.drop(missing, "missing_critical_fields",
                  "a critical field is empty: " + ", ".join(CRITICAL_FIELDS)
                  + " (airline/collection_time: real rows only)")

        # --- dates and times -------------------------------------
        df = self.df
        collection_date = pd.to_datetime(df["collection_date"], format="%Y-%m-%d", errors="coerce")
        travel_date = pd.to_datetime(df["travel_date"], format="%Y-%m-%d", errors="coerce")
        collection_time = pd.to_datetime(df["collection_time"], format="%H:%M:%S", errors="coerce")
        synthetic = df["data_type"] == storage.SYNTHETIC_DATA_TYPE
        bad = collection_date.isna() | travel_date.isna() | (collection_time.isna() & ~synthetic)
        self.drop(bad, "invalid_dates",
                  "collection_date/travel_date not YYYY-MM-DD or time not HH:MM:SS")

        df = self.df
        advance = pd.to_numeric(df["advance_days"], errors="coerce")
        gap = (
            pd.to_datetime(df["travel_date"], format="%Y-%m-%d")
            - pd.to_datetime(df["collection_date"], format="%Y-%m-%d")
        ).dt.days
        bad = advance.isna() | (advance != gap)
        self.drop(bad, "inconsistent_advance_days",
                  "advance_days is not travel_date - collection_date")

        # --- fares -------------------------------------------------
        df = self.df
        fare = pd.to_numeric(df["total_fare"], errors="coerce")
        self.drop(fare.isna(), "non_numeric_fare", "total_fare is not a number")

        df = self.df
        fare = pd.to_numeric(df["total_fare"], errors="coerce")
        self.drop(fare <= 0, "nonpositive_fare", "total_fare is zero or negative")

        # --- currency ---------------------------------------------
        df = self.df
        self.drop(~df["currency"].isin(config.ACCEPTED_CURRENCIES),
                  "unsupported_currency",
                  "currency not in " + ", ".join(sorted(config.ACCEPTED_CURRENCIES))
                  + " (never converted)")

        # --- route codes and basket membership --------------------
        df = self.df
        code = r"^[A-Z]{3}$"
        bad = ~df["origin"].str.match(code) | ~df["destination"].str.match(code)
        self.drop(bad, "invalid_airport_code", "origin/destination not a 3-letter IATA code")

        df = self.df
        routes = config.route_set()
        in_basket = pd.Series(
            [(o, d) in routes for o, d in zip(df["origin"], df["destination"])],
            index=df.index,
        )
        self.drop(~in_basket, "route_not_configured", "route not in config.ROUTES")

        df = self.df
        advance = pd.to_numeric(df["advance_days"], errors="coerce")
        self.drop(~advance.isin(config.BOOKING_WINDOWS), "window_not_configured",
                  "advance_days not in config.BOOKING_WINDOWS")

        # --- departure date ----------------------------------------
        df = self.df
        has_time = df["departure_time"] != ""
        bad = has_time & (df["departure_time"].str[:10] != df["travel_date"])
        self.drop(bad, "departure_date_mismatch", "departure date differs from travel_date")

        # --- duplicates --------------------------------------------
        df = self.df
        self.drop(df.duplicated("observation_id", keep="first"),
                  "duplicate_observation_id", "same stored observation appears twice")

        df = self.df.copy()
        df["_fare_key"] = pd.to_numeric(df["total_fare"]).map(lambda v: f"{v:.2f}")
        key = [c if c != "total_fare" else "_fare_key" for c in SNAPSHOT_KEY]
        order = df.sort_values(["collection_date", "collection_time"], kind="stable")
        duplicated = order.duplicated(key, keep="first").reindex(df.index)
        self.drop(duplicated, "same_day_snapshot_duplicate",
                  "same flight, travel date and fare already observed that day")

        return self.finish()

    def finish(self):

        df = self.df.copy()

        df["total_fare"] = pd.to_numeric(df["total_fare"])
        df["advance_days"] = pd.to_numeric(df["advance_days"]).astype(int)
        df["booking_window"] = df["advance_days"].map(config.window_label)

        for column in ["duration_minutes", "stops"]:
            df[column] = pd.to_numeric(df[column], errors="coerce").astype("Int64")

        df["route"] = df["origin"] + "-" + df["destination"]
        df["collection_timestamp"] = df["collection_date"] + " " + df["collection_time"]

        df = df.sort_values(
            ["collection_date", "collection_time", "origin", "destination",
             "advance_days", "total_fare", "observation_id"],
            kind="stable",
        )

        columns = storage.RAW_COLUMNS + CLEANED_EXTRA_COLUMNS

        return df[columns].reset_index(drop=True)


# ============================================================
# REPORT
# ============================================================

def coverage_table(df):
    """Observation counts per route x window (configured basket)."""

    rows = []

    for origin, destination in config.ROUTES:
        for days in config.BOOKING_WINDOWS:
            cell = df[
                (df["origin"] == origin)
                & (df["destination"] == destination)
                & (df["advance_days"] == days)
            ]
            real = cell[cell["data_type"] != storage.SYNTHETIC_DATA_TYPE]
            rows.append({
                "route": config.route_code(origin, destination),
                "booking_window": config.window_label(days),
                "observations": int(len(real)),
                "collection_dates": int(real["collection_date"].nunique()),
                "synthetic_estimates": int(len(cell) - len(real)),
            })

    return rows


def build_report(raw, cleaned, cleaner):

    real_raw = raw[raw["data_type"] != storage.SYNTHETIC_DATA_TYPE]

    missing_values = {
        column: int((real_raw[column] == "").sum())
        for column in real_raw.columns
        if column in storage.LEGACY_COLUMNS
    }

    synthetic_cleaned = cleaned["data_type"] == storage.SYNTHETIC_DATA_TYPE

    removed = {step["step"]: step["removed"] for step in cleaner.steps}

    duplicate_steps = ("duplicate_observation_id", "same_day_snapshot_duplicate")

    return {
        "generated_at": config.now_local().strftime("%Y-%m-%d %H:%M:%S"),
        "raw_file": "data/" + os.path.basename(config.RAW_FILE),
        "cleaned_file": "data/" + os.path.basename(config.CLEANED_FILE),
        "raw_rows": int(len(raw)),
        "raw_real_rows": int(len(real_raw)),
        "raw_synthetic_rows": int(len(raw) - len(real_raw)),
        "cleaned_rows": int(len(cleaned)),
        "cleaned_real_rows": int((~synthetic_cleaned).sum()),
        "cleaned_synthetic_rows": int(synthetic_cleaned.sum()),
        "removed_rows": int(len(raw) - len(cleaned)),
        "duplicates_removed": int(sum(removed.get(s, 0) for s in duplicate_steps)),
        "invalid_removed": int(
            sum(v for k, v in removed.items() if k not in duplicate_steps)
        ),
        "steps": cleaner.steps,
        "missing_values_raw": missing_values,
        "missing_values_cleaned": {
            column: int(cleaned[column].isna().sum() + (cleaned[column].astype(str) == "").sum())
            for column in ["aircraft", "arrival_time", "duration_minutes", "base_fare", "taxes_and_fees"]
        },
        "collection_runs_raw": int(raw["run_id"].nunique()),
        "collection_dates_cleaned": int(cleaned["collection_date"].nunique()),
        "first_collection": cleaned["collection_timestamp"].min() if len(cleaned) else None,
        "last_collection": cleaned["collection_timestamp"].max() if len(cleaned) else None,
        "currencies": sorted(cleaned["currency"].unique().tolist()),
        "coverage": coverage_table(cleaned),
        "dedup_rule": (
            "Same collection date + route + travel date + flight numbers + "
            "departure/arrival time + stops + fare + currency = one "
            "observation (earliest kept)."
        ),
        "base_fare_and_taxes": (
            "Not provided separately by Google Flights via SerpApi; left "
            "blank, never estimated."
        ),
    }


# ============================================================
# MAIN
# ============================================================

def clean(raw_path=None, cleaned_path=None,
          rejected_path=None,
          report_path=None, logger=None):
    """Clean the raw file and save outputs. Returns the report dict."""

    raw_path = raw_path or config.RAW_FILE
    cleaned_path = cleaned_path or config.CLEANED_FILE
    rejected_path = rejected_path or config.REJECTED_FILE
    report_path = report_path or config.CLEANING_REPORT_FILE

    logger = logger or config.get_logger("cleaning")

    if not os.path.exists(raw_path):
        raise CleaningError(f"Raw file not found: {raw_path}")

    raw = storage.load_raw(raw_path)

    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise CleaningError("Raw file is missing columns: " + ", ".join(missing))

    if raw.empty:
        raise CleaningError(
            "Raw file has no observations. Existing cleaned output was left unchanged."
        )

    logger.info("Raw observations loaded: %d", len(raw))

    cleaner = Cleaner(normalise(raw))
    cleaned = cleaner.run()

    for step in cleaner.steps:
        logger.info("%-30s removed %5d  -> %d rows",
                    step["step"], step["removed"], step["rows_after"])

    if cleaned.empty:
        raise CleaningError(
            "No valid observations remain after cleaning; outputs unchanged."
        )

    rejected = (
        pd.concat(cleaner.rejected, ignore_index=True)
        if cleaner.rejected
        else pd.DataFrame(columns=list(raw.columns) + ["rejection_step", "rejection_reason"])
    )
    rejected = rejected[[c for c in rejected.columns if c != "flight_key"]]

    report = build_report(raw, cleaned, cleaner)

    # Each file is replaced atomically: a failed save keeps that file's
    # previous version intact and stops the remaining saves.
    storage.atomic_write_csv(cleaned, cleaned_path)
    storage.atomic_write_csv(rejected, rejected_path)
    storage.atomic_write_json(report, report_path)

    logger.info("Cleaned observations saved: %d (removed %d: %d duplicates, %d invalid)",
                report["cleaned_rows"], report["removed_rows"],
                report["duplicates_removed"], report["invalid_removed"])

    empty_cells = [f"{c['route']} {c['booking_window']}" for c in report["coverage"]
                   if c["observations"] == 0]
    if empty_cells:
        logger.warning("Route/window cells with no cleaned data: %s", ", ".join(empty_cells))

    return report


def main():

    logger = config.get_logger("cleaning", os.path.join(config.LOG_DIR, "pipeline.log"))

    try:
        clean(logger=logger)
    except (CleaningError, storage.FileSaveError) as error:
        logger.error("%s", error)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
