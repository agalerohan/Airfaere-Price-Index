"""
Central configuration for the Airfare Price Index prototype.

Every script (collector, cleaner, analysis, index, pipeline, dashboard)
reads routes, booking windows, file paths and index settings from here,
so a change made in this file applies to the whole project.

The SerpApi key is NOT stored here. It is read from the .env file in the
project folder (see .env.example) by get_serpapi_key().
"""

import logging
import os
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - Python < 3.9
    ZoneInfo = None


# ============================================================
# PROJECT PATHS
# ============================================================

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

ENV_FILE = os.path.join(PROJECT_ROOT, ".env")

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")

RAW_FILE = os.path.join(DATA_DIR, "airfare_observations.csv")
CLEANED_FILE = os.path.join(DATA_DIR, "cleaned_airfare_observations.csv")
REJECTED_FILE = os.path.join(DATA_DIR, "rejected_observations.csv")
CLEANING_REPORT_FILE = os.path.join(DATA_DIR, "cleaning_report.json")

COLLECTION_LOG_FILE = os.path.join(DATA_DIR, "collection_log.csv")
COLLECTION_STATUS_FILE = os.path.join(DATA_DIR, "collection_status.json")
RAW_RESPONSE_DIR = os.path.join(DATA_DIR, "raw_responses")

ANALYSIS_SUMMARY_FILE = os.path.join(DATA_DIR, "analysis_summary.json")
PRICE_CHANGES_FILE = os.path.join(DATA_DIR, "price_changes.csv")

INDEX_FILE = os.path.join(DATA_DIR, "airfare_price_index.csv")
DAILY_INDEX_FILE = os.path.join(DATA_DIR, "daily_airfare_price_index.csv")
WEEKLY_INDEX_FILE = os.path.join(DATA_DIR, "weekly_airfare_price_index.csv")
MONTHLY_INDEX_FILE = os.path.join(DATA_DIR, "monthly_airfare_price_index.csv")
INDEX_METADATA_FILE = os.path.join(DATA_DIR, "index_metadata.json")

DGCA_DIR = os.path.join(DATA_DIR, "dgca")
DGCA_REFERENCE_FILE = os.path.join(DGCA_DIR, "dgca_reference_fares.csv")
DGCA_TRAFFIC_FILE = os.path.join(DGCA_DIR, "dgca_route_traffic.csv")
BACKTEST_RESULTS_FILE = os.path.join(DATA_DIR, "backtest_results.csv")
BACKTEST_REPORT_FILE = os.path.join(DATA_DIR, "backtest_report.json")


# ============================================================
# ROUTE BASKET
# ============================================================
# (origin IATA code, destination IATA code). One-way, in this direction.

ROUTES = [
    ("DEL", "BOM"),
    ("DEL", "BLR"),
    ("BOM", "BLR"),
    ("DEL", "CCU"),
    ("BLR", "HYD"),
]

AIRPORTS = {
    "DEL": "Delhi (Indira Gandhi International)",
    "BOM": "Mumbai (Chhatrapati Shivaji Maharaj International)",
    "BLR": "Bengaluru (Kempegowda International)",
    "CCU": "Kolkata (Netaji Subhas Chandra Bose International)",
    "HYD": "Hyderabad (Rajiv Gandhi International)",
}


# ============================================================
# ADVANCE-BOOKING WINDOWS
# ============================================================
# T+n means: travel_date = collection_date + n calendar days, where
# collection_date is the India (Asia/Kolkata) calendar date on which the
# collection run STARTED. A run that starts at 23:58 and finishes after
# midnight keeps the start date for all of its requests.

BOOKING_WINDOWS = [1, 7, 15, 30, 45]


# ============================================================
# TIME
# ============================================================

TIMEZONE_NAME = "Asia/Kolkata"

# Time of the daily Windows Task Scheduler job "AirfarePriceIndex"
# (docs/setup_windows.md). Shown on the dashboard; change both together.
COLLECTION_SCHEDULE_TIME = "12:00"


def local_timezone():

    if ZoneInfo is not None:
        try:
            return ZoneInfo(TIMEZONE_NAME)
        except Exception:  # tzdata missing on some Windows installs
            pass

    return timezone(timedelta(hours=5, minutes=30), "IST")


def now_local():
    """Current India time as a naive datetime (how the CSVs store time)."""

    return datetime.now(local_timezone()).replace(tzinfo=None)


# ============================================================
# SERPAPI (the ONLY live airfare source)
# ============================================================

SOURCE_LABEL = "Google Flights data accessed through SerpApi"

# Value written by the first version of the collector. Kept in the raw
# file unchanged; the cleaner maps it to SOURCE_LABEL.
LEGACY_SOURCE_LABELS = {"SerpApi Google Flights"}

# Label of gap-filling estimates made by analysis/fill_missing_dates.py.
# They are NOT observations and never come from SerpApi.
SYNTHETIC_SOURCE_LABEL = "Synthetic Interpolation — Not Live Data"

SERPAPI_URL = "https://serpapi.com/search"
SERPAPI_ACCOUNT_URL = "https://serpapi.com/account"

SERPAPI_SEARCH_SETTINGS = {
    "engine": "google_flights",
    "type": "2",            # 2 = one-way
    "travel_class": "1",    # 1 = economy
    "adults": "1",
    "currency": "INR",
    "hl": "en",
    # gl = Google country. All stored data so far was collected with
    # SerpApi's default ("us"). Kept explicit so the market does not
    # silently change; switching it may shift prices (see docs).
    "gl": "us",
}

REQUEST_TIMEOUT_SECONDS = 45
MAX_RETRIES = 3                  # retries after the first attempt
RETRY_BACKOFF_SECONDS = 2        # 2 s, 4 s, 8 s ...
DELAY_BETWEEN_REQUESTS_SECONDS = 1.0

# Hard cap on searches per run (5 routes x 5 windows = 25)
MAX_REQUESTS_PER_RUN = 25

# Ask SerpApi's free Account API how many searches are left before a run
CHECK_QUOTA_BEFORE_RUN = True

# Keep each JSON response (api key never included) for debugging
SAVE_RAW_RESPONSES = True


# ============================================================
# DATA VALIDATION
# ============================================================

# Fares in any other currency are rejected, never converted.
ACCEPTED_CURRENCIES = {"INR"}

RAW_SCHEMA_VERSION = "2"


# ============================================================
# SYNTHETIC GAP FILLING (analysis/fill_missing_dates.py)
# ============================================================
# Daily calendar to fill (inclusive). End None = always fill up to today
# (India time). 20-26 Sep 2026 is BEFORE the first real collection
# (27 Sep): those days are pre-collection estimates (flat copy of the
# first real value), shown on the dashboard as such.
SYNTHETIC_FILL_START = "2026-09-20"
SYNTHETIC_FILL_END = None

# Outside the first/last real date of a route x window cell, the nearest
# real value is carried flat (no trend is invented). None = no limit, so
# every missing day is filled; a number N limits the carry to N days and
# leaves longer gaps missing.
SYNTHETIC_MAX_NEAREST_DAYS = None

# True = synthetic rows only on dates when no real collection happened.
# A collection date is never filled, even for a route/window it missed.
SYNTHETIC_ONLY_UNCOLLECTED_DATES = True

GAP_REPORT_FILE = os.path.join(PROJECT_ROOT, "reports", "data_gap_report.csv")


# ============================================================
# INDEX METHODOLOGY
# ============================================================

METHODOLOGY_VERSION = "2.0"

# Base period. A date (YYYY-MM-DD) or None for "first date on which every
# route x window cell of the configured basket has data".
# Weekly base = the ISO week containing this date.
# Monthly base = the calendar month containing this date.
BASE_DATE = "2026-10-18"

# Minimum deduplicated observations a route x window cell needs on a
# day before its median fare is used.
MIN_OBSERVATIONS_PER_CELL = 3

# Aggregate indexes (route, window, overall) are published only when at
# least this share of their base basket cells is present. Below 100 %
# they are flagged "partial_coverage".
MIN_BASKET_COVERAGE = 0.75

# Airline comparisons need at least this many observations per airline
MIN_OBSERVATIONS_PER_AIRLINE = 10


# ============================================================
# HELPERS
# ============================================================

def route_code(origin, destination):

    return f"{origin}-{destination}"


def window_label(advance_days):

    return f"T+{int(advance_days)}"


def route_set():

    return set(ROUTES)


class MissingApiKeyError(RuntimeError):
    """Raised when SERPAPI_API_KEY is not configured."""


def get_serpapi_key():
    """
    Return the SerpApi key from the environment or the project's .env.

    The key is never printed or logged. Call register_secret() so the
    logging filter can redact it if it ever appears in a message.
    """

    try:
        from dotenv import load_dotenv
        # override=True: the key in .env always wins, so swapping keys is
        # just an edit of .env (each run is a new process).
        load_dotenv(ENV_FILE, override=True)
    except ImportError:
        pass

    key = (os.environ.get("SERPAPI_API_KEY") or "").strip()

    if not key or key.lower().startswith("your_") or key == "...":
        raise MissingApiKeyError(
            "SERPAPI_API_KEY is not set. Copy .env.example to .env in the "
            "project folder and put your SerpApi key there."
        )

    register_secret(key)

    return key


# ------------------------------------------------------------
# Secret redaction for logs and error messages
# ------------------------------------------------------------

_SECRETS = set()


def register_secret(value):

    if value:
        _SECRETS.add(value)


def redact(text):
    """Replace any registered secret (and api_key=... pairs) with ***."""

    if text is None:
        return text

    text = str(text)

    for secret in _SECRETS:
        text = text.replace(secret, "***")

    import re

    return re.sub(r"(api_key=)[^&\s'\"]+", r"\1***", text)


class RedactingFilter(logging.Filter):

    def filter(self, record):

        record.msg = redact(record.getMessage())
        record.args = ()

        return True


def get_logger(name, log_file=None):
    """Console logger (and optional file) that never prints secrets."""

    logger = logging.getLogger(name)

    if getattr(logger, "_airfare_configured", False):
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    handlers = [logging.StreamHandler()]

    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(RedactingFilter())
        logger.addHandler(handler)

    logger._airfare_configured = True

    return logger
