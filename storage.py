"""
Safe file storage helpers shared by every pipeline stage.

* Atomic writes: data is written to a temporary file in the same folder
  and then swapped in with os.replace(). If anything fails (for example
  the CSV is open in Excel, which locks it on Windows) the previous file
  is left exactly as it was and FileSaveError is raised.
* Raw observation schema, stable observation IDs and the one-time
  migration of the original (v1) raw file to the current schema.
"""

import csv
import hashlib
import io
import json
import os
import tempfile
import time

import pandas as pd

import config


class FileSaveError(RuntimeError):
    """A file could not be saved; the previous version is unchanged."""


# ============================================================
# ATOMIC WRITES
# ============================================================

REPLACE_RETRIES = 3
REPLACE_RETRY_SECONDS = 0.5


def _atomic_write_bytes(path, data):

    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)

    name = os.path.basename(path)

    fd, temp_path = tempfile.mkstemp(
        prefix=f".{name}.", suffix=".tmp", dir=folder
    )

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())

        last_error = None

        for attempt in range(REPLACE_RETRIES):
            try:
                os.replace(temp_path, path)
                return path
            except PermissionError as error:
                last_error = error
                time.sleep(REPLACE_RETRY_SECONDS * (attempt + 1))

        raise FileSaveError(
            f"Could not save {name}: the file is locked, probably because "
            "it is open in Excel or another program. Close it and run the "
            "step again. The previous version of the file was kept "
            "unchanged."
        ) from last_error

    except OSError as error:
        if isinstance(error, PermissionError):
            raise FileSaveError(
                f"Could not save {name}: permission denied. Close any "
                "program using the file and try again. The previous "
                "version was kept unchanged."
            ) from error
        raise FileSaveError(
            f"Could not save {name}: {error.strerror or error}. "
            "The previous version was kept unchanged."
        ) from error

    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


def atomic_write_csv(df, path):
    """Write a DataFrame to CSV atomically (UTF-8, no index)."""

    buffer = io.StringIO()
    df.to_csv(buffer, index=False, lineterminator="\n")

    return _atomic_write_bytes(path, buffer.getvalue().encode("utf-8"))


def atomic_write_json(data, path):

    text = json.dumps(data, indent=2, ensure_ascii=False, default=str)

    return _atomic_write_bytes(path, (text + "\n").encode("utf-8"))


def atomic_write_text(text, path):
    """Write arbitrary string content to a file atomically (UTF-8)."""

    return _atomic_write_bytes(path, text.encode("utf-8"))


def read_json(path, default=None):

    if not os.path.exists(path):
        return default

    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return default


def read_csv_text(path):
    """Read a CSV keeping every value exactly as text ('' for blanks)."""

    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


# ============================================================
# RAW OBSERVATION SCHEMA (version 2)
# ============================================================

RAW_COLUMNS = [
    "observation_id",
    "run_id",
    "collection_date",
    "collection_time",
    "collection_timezone",
    "airline",
    "origin",
    "destination",
    "travel_date",
    "advance_days",
    "booking_window",
    "flight_number",
    "segment_flight_numbers",
    "aircraft",
    "departure_time",
    "arrival_time",
    "duration_minutes",
    "stops",
    "layover_airports",
    "base_fare",
    "taxes_and_fees",
    "total_fare",
    "currency",
    "source",
    "result_group",
    "search_id",
    "collector_version",
    "schema_version",
    "data_type",
    "is_synthetic",
]

# Provenance values (see docs/data_dictionary.md)
REAL_DATA_TYPE = "REAL_SERPAPI"
SYNTHETIC_DATA_TYPE = "SYNTHETIC_INTERPOLATED"

# Columns of the original collector (schema version 1)
LEGACY_COLUMNS = [
    "collection_date",
    "collection_time",
    "airline",
    "origin",
    "destination",
    "travel_date",
    "advance_days",
    "flight_number",
    "aircraft",
    "departure_time",
    "arrival_time",
    "duration_minutes",
    "stops",
    "total_fare",
    "currency",
    "source",
]


def make_run_id(collection_date, collection_time):
    """'2026-10-18', '16:36:33' -> '20261018T163633'."""

    return (
        str(collection_date).replace("-", "")
        + "T"
        + str(collection_time).replace(":", "")
    )


def make_observation_id(record):
    """
    Stable ID of one stored observation: a hash of the run, route,
    travel date, flight identity and fare. Saving the same parsed
    observation twice produces the same ID, so it is written only once.
    """

    flight_key = (
        record.get("segment_flight_numbers")
        or record.get("flight_number")
        or ""
    )

    parts = [
        record.get("run_id", ""),
        record.get("origin", ""),
        record.get("destination", ""),
        record.get("travel_date", ""),
        record.get("airline", ""),
        flight_key,
        record.get("departure_time", ""),
        record.get("arrival_time", ""),
        record.get("stops", ""),
        record.get("total_fare", ""),
        record.get("currency", ""),
    ]

    text = "|".join("" if part is None else str(part) for part in parts)

    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def raw_schema_version(path=None):
    """'2' for the current schema, '1' for the original, None if absent."""

    path = path or config.RAW_FILE

    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return None

    with open(path, encoding="utf-8", newline="") as handle:
        header = next(csv.reader(handle), [])

    if "observation_id" in header and "schema_version" in header:
        return config.RAW_SCHEMA_VERSION

    if set(LEGACY_COLUMNS).issubset(header):
        return "1"

    return "unknown"


def migrate_legacy_frame(old):
    """
    Convert a v1 raw table (all values as text) to the v2 schema.
    Every original value is copied unchanged; only new columns are added.
    """

    new = pd.DataFrame(index=old.index)

    for column in RAW_COLUMNS:
        new[column] = old[column] if column in old.columns else ""

    new["run_id"] = [
        make_run_id(date, time_)
        for date, time_ in zip(old["collection_date"], old["collection_time"])
    ]

    new["collection_timezone"] = config.TIMEZONE_NAME

    new["booking_window"] = [
        f"T+{value}" if str(value).strip().isdigit() else ""
        for value in old["advance_days"]
    ]

    new["collector_version"] = "1-legacy"
    new["schema_version"] = config.RAW_SCHEMA_VERSION
    new["data_type"] = REAL_DATA_TYPE
    new["is_synthetic"] = "False"

    ids = [make_observation_id(row) for row in new.to_dict("records")]

    # Should never happen (no repeated rows inside one run), but keep IDs
    # unique by numbering any repeat instead of dropping data.
    seen = {}
    unique_ids = []

    for value in ids:
        count = seen.get(value, 0)
        seen[value] = count + 1
        unique_ids.append(value if count == 0 else f"{value}-{count}")

    new["observation_id"] = unique_ids

    return new[RAW_COLUMNS]


def migrate_raw_file(path=None, logger=None):
    """
    One-time, verified migration of the raw CSV to schema v2.

    Returns True if the file was migrated, False if no change was needed.
    The file is replaced only after checking that every original row and
    value is present, unchanged and in the same order.
    """

    path = path or config.RAW_FILE

    version = raw_schema_version(path)

    if version in (None, config.RAW_SCHEMA_VERSION):
        return False

    if version != "1":
        raise ValueError(
            f"{os.path.basename(path)} has an unrecognised header; "
            "it was not changed."
        )

    old = read_csv_text(path)
    new = migrate_legacy_frame(old)

    if len(new) != len(old):
        raise ValueError("Migration check failed: row count changed.")

    for column in old.columns:
        if not new[column].equals(old[column]):
            raise ValueError(
                f"Migration check failed: column {column} changed."
            )

    atomic_write_csv(new, path)

    check = read_csv_text(path)

    for column in old.columns:
        if not check[column].equals(old[column]):
            raise ValueError(
                "Migration verification after saving failed for column "
                f"{column}. Restore the backup copy of the raw file."
            )

    if logger:
        logger.info(
            "Raw file migrated to schema v%s: %d rows kept unchanged, "
            "new columns added.",
            config.RAW_SCHEMA_VERSION,
            len(new),
        )

    return True


def load_raw(path=None):
    """Raw observations as text in the v2 schema (empty frame if none)."""

    path = path or config.RAW_FILE

    version = raw_schema_version(path)

    if version is None:
        return pd.DataFrame(columns=RAW_COLUMNS)

    df = read_csv_text(path)

    if version == "1":
        return migrate_legacy_frame(df)

    for column in RAW_COLUMNS:
        if column not in df.columns:
            df[column] = ""

    return with_provenance(df)


def with_provenance(df):
    """Rows saved before provenance columns existed are real SerpApi rows."""

    df = df.copy()
    blank = df["data_type"].astype(str).str.strip() == ""
    df.loc[blank, "data_type"] = REAL_DATA_TYPE
    df["is_synthetic"] = (df["data_type"] == SYNTHETIC_DATA_TYPE).map({True: "True", False: "False"})

    return df


def append_raw_observations(records, path=None):
    """
    Add new observations to the raw file without touching existing rows.

    Rows whose observation_id already exists are skipped. The whole file
    is rewritten atomically, so a failed save leaves the old file intact.
    Returns the number of rows actually added.
    """

    path = path or config.RAW_FILE

    if not records:
        return 0

    migrate_raw_file(path)

    existing = load_raw(path)

    new = pd.DataFrame(records)

    for column in RAW_COLUMNS:
        if column not in new.columns:
            new[column] = ""

    new = new[RAW_COLUMNS].fillna("").astype(str)

    known = set(existing["observation_id"])
    new = new[~new["observation_id"].isin(known)]
    new = new.drop_duplicates("observation_id")

    if new.empty:
        return 0

    combined = pd.concat([existing[RAW_COLUMNS], new], ignore_index=True)

    atomic_write_csv(combined, path)

    return len(new)


def append_csv_rows(rows, path, columns):
    """Append log rows to a small CSV (atomic rewrite)."""

    if not rows:
        return

    if os.path.exists(path) and os.path.getsize(path) > 0:
        existing = read_csv_text(path)
    else:
        existing = pd.DataFrame(columns=columns)

    for column in columns:
        if column not in existing.columns:
            existing[column] = ""

    new = pd.DataFrame(rows)

    for column in columns:
        if column not in new.columns:
            new[column] = ""

    combined = pd.concat(
        [existing[columns], new[columns].fillna("").astype(str)],
        ignore_index=True,
    )

    atomic_write_csv(combined, path)
