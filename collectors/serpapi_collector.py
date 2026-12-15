"""
SerpApi Google Flights collector.

Source: "Google Flights data accessed through SerpApi" - the ONLY live
airfare source of this project. No airline or OTA website is contacted.

For every route x booking window in config.py it requests one-way economy
fares in INR for travel_date = collection_date + n days, validates the
response, and appends valid observations to data/airfare_observations.csv.

Safety rules
* The API key is read from .env and never printed, logged or saved.
* A failed request is logged as failed - never as an empty success.
* No observation is ever invented. Existing rows are never changed.
* Quota exhaustion or an invalid key stops the run immediately.

Usage (PowerShell, from the project folder):
    .venv\\Scripts\\python.exe collectors\\serpapi_collector.py --dry-run
    .venv\\Scripts\\python.exe collectors\\serpapi_collector.py
    .venv\\Scripts\\python.exe collectors\\serpapi_collector.py --routes DEL-BOM --windows 7
"""

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import timedelta

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd  # noqa: E402
import requests  # noqa: E402

import config  # noqa: E402
import storage  # noqa: E402


COLLECTOR_VERSION = "2.0"

LOG_COLUMNS = [
    "run_id",
    "request_time",
    "origin",
    "destination",
    "advance_days",
    "booking_window",
    "travel_date",
    "status",
    "http_status",
    "attempts",
    "flight_options",
    "valid_observations",
    "rejected_options",
    "saved_observations",
    "search_id",
    "response_seconds",
    "message",
]

def pending_dir():

    return os.path.join(config.DATA_DIR, "pending")

# Request outcome codes
SUCCESS = "success"
NO_RESULTS = "no_results"
API_ERROR = "api_error"
HTTP_ERROR = "http_error"
NETWORK_ERROR = "network_error"
INVALID_RESPONSE = "invalid_response"
QUOTA_EXCEEDED = "quota_exceeded"
AUTH_ERROR = "auth_error"
NOT_ATTEMPTED = "not_attempted"

# Outcomes that make every further request pointless
FATAL_STATUSES = {QUOTA_EXCEEDED, AUTH_ERROR}

KEY_ACTION = (
    "ACTION NEEDED: replace SERPAPI_API_KEY in the .env file with a SerpApi "
    "key that has searches left (or wait for the monthly reset). No code "
    "change is needed; the next run uses the new key. Stored data is unchanged."
)

TIME_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2} \d{1,2}:\d{2}$")


class SerpApiRequestError(Exception):

    def __init__(self, status, message, http_status=None, attempts=0):

        super().__init__(message)

        self.attempts = attempts

        self.status = status
        self.message = config.redact(message)
        self.http_status = http_status


# ============================================================
# RESULT OBJECTS
# ============================================================

@dataclass
class RequestResult:

    origin: str
    destination: str
    advance_days: int
    travel_date: str
    status: str = NOT_ATTEMPTED
    http_status: int = None
    attempts: int = 0
    flight_options: int = 0
    observations: list = field(default_factory=list)
    rejected: dict = field(default_factory=dict)
    search_id: str = ""
    seconds: float = 0.0
    message: str = ""


@dataclass
class CollectionResult:

    run_id: str
    started_at: str
    finished_at: str = ""
    status: str = "not_started"
    dry_run: bool = False
    requests_planned: int = 0
    requests_attempted: int = 0
    successful_requests: int = 0
    no_result_requests: int = 0
    failed_requests: int = 0
    observations_collected: int = 0
    observations_saved: int = 0
    duplicates_skipped: int = 0
    missing_combinations: list = field(default_factory=list)
    duration_seconds: float = 0.0
    last_successful_collection: str = None
    last_successful_search: str = None
    last_successful_search_with_flights: str = None
    last_newly_stored_observation: str = None
    last_failed_search: str = None
    save_error: str = None
    key_problem: bool = False
    messages: list = field(default_factory=list)
    requests: list = field(default_factory=list)

    def summary(self):

        data = dict(self.__dict__)
        data.pop("requests")
        data["request_outcomes"] = [
            {
                "route": config.route_code(r.origin, r.destination),
                "booking_window": config.window_label(r.advance_days),
                "travel_date": r.travel_date,
                "status": r.status,
                "observations": len(r.observations),
                "message": r.message,
            }
            for r in self.requests
        ]

        return data


# ============================================================
# SERPAPI REQUESTS
# ============================================================

def build_params(origin, destination, travel_date, api_key):

    params = dict(config.SERPAPI_SEARCH_SETTINGS)

    params.update({
        "departure_id": origin,
        "arrival_id": destination,
        "outbound_date": travel_date,
        "api_key": api_key,
    })

    return params


def classify_api_error(message):

    text = (message or "").lower()

    if "run out of searches" in text or "exceeded" in text or "limit" in text:
        return QUOTA_EXCEEDED

    if "invalid api key" in text or "api key" in text and "invalid" in text:
        return AUTH_ERROR

    if "hasn't returned any results" in text or "no results" in text:
        return NO_RESULTS

    return API_ERROR


def fetch_flights(session, origin, destination, travel_date, api_key,
                  sleep=time.sleep):
    """
    One Google Flights search with limited retries.

    Returns (json_data, http_status, attempts).
    Raises SerpApiRequestError with a status code on failure.
    """

    try:
        return _fetch(session, origin, destination, travel_date, api_key, sleep)
    except SerpApiRequestError as error:
        error.attempts = error.attempts or _fetch.attempts
        raise


def _fetch(session, origin, destination, travel_date, api_key, sleep):

    params = build_params(origin, destination, travel_date, api_key)

    attempts = 0
    last_error = None

    for attempt in range(config.MAX_RETRIES + 1):

        attempts += 1
        _fetch.attempts = attempts

        if attempt:
            sleep(config.RETRY_BACKOFF_SECONDS * (2 ** (attempt - 1)))

        try:
            response = session.get(
                config.SERPAPI_URL,
                params=params,
                timeout=config.REQUEST_TIMEOUT_SECONDS,
            )

        except requests.Timeout:
            last_error = SerpApiRequestError(
                NETWORK_ERROR,
                f"Timed out after {config.REQUEST_TIMEOUT_SECONDS} s",
            )
            continue

        except requests.RequestException as error:
            # The exception text contains the request URL (with the key),
            # so only the exception type is reported.
            last_error = SerpApiRequestError(
                NETWORK_ERROR, f"Network error ({type(error).__name__})"
            )
            continue

        status_code = response.status_code

        try:
            data = response.json()
        except ValueError:
            data = None

        api_message = data.get("error") if isinstance(data, dict) else None

        if status_code == 200 and isinstance(data, dict) and not api_message:
            return data, status_code, attempts

        if status_code == 401:
            raise SerpApiRequestError(
                AUTH_ERROR,
                api_message or "SerpApi rejected the API key (HTTP 401)",
                status_code,
            )

        if api_message:
            kind = classify_api_error(api_message)

            if kind in (QUOTA_EXCEEDED, AUTH_ERROR, NO_RESULTS):
                raise SerpApiRequestError(kind, api_message, status_code)

        if status_code == 429 or status_code >= 500:
            last_error = SerpApiRequestError(
                QUOTA_EXCEEDED if status_code == 429 else HTTP_ERROR,
                api_message or f"HTTP {status_code}",
                status_code,
            )
            continue

        if status_code == 200 and data is None:
            raise SerpApiRequestError(
                INVALID_RESPONSE, "Response was not valid JSON", status_code
            )

        raise SerpApiRequestError(
            API_ERROR if api_message else HTTP_ERROR,
            api_message or f"HTTP {status_code}",
            status_code,
        )

    raise last_error


def check_quota(session, api_key):
    """
    Searches left this month from SerpApi's Account API (free call).
    Returns an int, or None if it could not be determined.
    """

    try:
        response = session.get(
            config.SERPAPI_ACCOUNT_URL,
            params={"api_key": api_key},
            timeout=config.REQUEST_TIMEOUT_SECONDS,
        )

        if response.status_code != 200:
            return None

        data = response.json()

        left = data.get("total_searches_left", data.get("plan_searches_left"))

        return int(left) if left is not None else None

    except (requests.ConnectionError, requests.Timeout) as error:
        # No internet / SerpApi unreachable: say so instead of trying
        # 25 searches that would all fail the same way.
        raise SerpApiRequestError(
            NETWORK_ERROR,
            f"Cannot reach serpapi.com ({type(error).__name__}). Check the "
            "internet connection and try again.",
        )

    except (requests.RequestException, ValueError, TypeError):
        return None


# Stop the run after this many network failures in a row
MAX_CONSECUTIVE_NETWORK_ERRORS = 3


# ============================================================
# RESPONSE PARSING
# ============================================================

def _text(value):

    return "" if value is None else str(value).strip()


def parse_option(option, origin, destination, travel_date, currency):
    """
    One flight option -> (observation fields, None) or (None, reason).
    Only values actually present in the response are used.
    """

    segments = option.get("flights")

    if not isinstance(segments, list) or not segments:
        return None, "no_segments"

    price = option.get("price")

    if price is None or isinstance(price, bool):
        return None, "missing_price"

    if isinstance(price, str):
        cleaned_price = re.sub(r"^(INR|RS\.?|₹|\$)\s*", "", price.strip(), flags=re.IGNORECASE).replace(",", "")
    else:
        cleaned_price = price

    try:
        total_fare = float(cleaned_price)
    except (TypeError, ValueError):
        return None, "invalid_price"

    if total_fare <= 0:
        return None, "nonpositive_price"

    first, last = segments[0], segments[-1]

    departure = first.get("departure_airport") or {}
    arrival = last.get("arrival_airport") or {}

    if _text(departure.get("id")).upper() != origin:
        return None, "origin_mismatch"

    if _text(arrival.get("id")).upper() != destination:
        return None, "destination_mismatch"

    departure_time = _text(departure.get("time"))
    arrival_time = _text(arrival.get("time"))

    if not TIME_PATTERN.match(departure_time):
        return None, "invalid_departure_time"

    if departure_time[:10] != travel_date:
        return None, "travel_date_mismatch"

    flight_numbers = [
        _text(segment.get("flight_number")) for segment in segments
    ]

    airline = _text(first.get("airline"))

    if not airline:
        return None, "missing_airline"

    layovers = [
        _text((layover or {}).get("id"))
        for layover in option.get("layovers") or []
    ]

    if not layovers and len(segments) > 1:
        layovers = [
            _text((segment.get("arrival_airport") or {}).get("id"))
            for segment in segments[:-1]
        ]

    duration = option.get("total_duration")

    fare_text = (
        str(int(total_fare)) if total_fare.is_integer() else f"{total_fare:.2f}"
    )

    return {
        "airline": airline,
        "origin": origin,
        "destination": destination,
        "travel_date": travel_date,
        "flight_number": flight_numbers[0],
        "segment_flight_numbers": "|".join(flight_numbers),
        "aircraft": _text(first.get("airplane")),
        "departure_time": departure_time,
        "arrival_time": arrival_time if TIME_PATTERN.match(arrival_time) else "",
        "duration_minutes": _text(duration) if isinstance(duration, (int, float)) else "",
        "stops": str(len(segments) - 1),
        "layover_airports": "|".join(code for code in layovers if code),
        # Google Flights via SerpApi returns only the total price
        "base_fare": "",
        "taxes_and_fees": "",
        "total_fare": fare_text,
        "currency": currency,
    }, None


def extract_observations(data, origin, destination, travel_date,
                         advance_days, run_id, collection_date,
                         collection_time):
    """
    Parse a SerpApi Google Flights response.

    Returns (observations, flight_option_count, rejected_reason_counts).
    Raises SerpApiRequestError if the response structure is unusable.
    """

    if not isinstance(data, dict):
        raise SerpApiRequestError(INVALID_RESPONSE, "Response is not an object")

    metadata = data.get("search_metadata") or {}

    if metadata.get("status") not in (None, "Success"):
        raise SerpApiRequestError(
            API_ERROR, f"Search status: {metadata.get('status')}"
        )

    groups = []

    for name in ("best_flights", "other_flights"):

        value = data.get(name)

        if value is None:
            continue

        if not isinstance(value, list):
            raise SerpApiRequestError(
                INVALID_RESPONSE, f"'{name}' is not a list"
            )

        groups.extend((name, option) for option in value)

    currency = _text(
        (data.get("search_parameters") or {}).get("currency")
    ).upper()

    if groups and not currency:
        raise SerpApiRequestError(
            INVALID_RESPONSE,
            "Response does not confirm the fare currency; nothing was saved",
        )

    observations = []
    rejected = {}
    seen = set()

    for group_name, option in groups:

        if not isinstance(option, dict):
            rejected["malformed_option"] = rejected.get("malformed_option", 0) + 1
            continue

        fields, reason = parse_option(
            option, origin, destination, travel_date, currency
        )

        if reason:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue

        record = {
            "run_id": run_id,
            "collection_date": collection_date,
            "collection_time": collection_time,
            "collection_timezone": config.TIMEZONE_NAME,
            "advance_days": str(advance_days),
            "booking_window": config.window_label(advance_days),
            "source": config.SOURCE_LABEL,
            "result_group": group_name,
            "search_id": _text(metadata.get("id")),
            "collector_version": COLLECTOR_VERSION,
            "schema_version": config.RAW_SCHEMA_VERSION,
            "data_type": storage.REAL_DATA_TYPE,
            "is_synthetic": "False",
        }
        record.update(fields)
        record["observation_id"] = storage.make_observation_id(record)

        # The same option can be listed in both groups
        if record["observation_id"] in seen:
            rejected["duplicate_in_response"] = (
                rejected.get("duplicate_in_response", 0) + 1
            )
            continue

        seen.add(record["observation_id"])
        observations.append(record)

    return observations, len(groups), rejected


# ============================================================
# SNAPSHOT DEDUPLICATION
# ============================================================

def snapshot_key(record):
    """
    Same-day snapshot rule (documented in docs/data_dictionary.md):
    the same flight on the same route and travel date, at the same fare,
    observed again on the same collection date is not a new observation.
    """

    return (
        record.get("collection_date"),
        record.get("origin"),
        record.get("destination"),
        record.get("travel_date"),
        record.get("segment_flight_numbers") or record.get("flight_number"),
        record.get("departure_time"),
        record.get("arrival_time"),
        str(record.get("stops")),
        _normalise_fare(record.get("total_fare")),
        record.get("currency"),
    )


def _normalise_fare(value):

    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return str(value)


def existing_snapshot_keys(raw, collection_date):

    today = raw[raw["collection_date"] == collection_date]

    return {snapshot_key(row) for row in today.to_dict("records")}


# ============================================================
# FILE OUTPUT
# ============================================================

def save_raw_response(data, run_id, origin, destination, advance_days):

    if not config.SAVE_RAW_RESPONSES or not isinstance(data, dict):
        return

    folder = os.path.join(config.RAW_RESPONSE_DIR, run_id)
    path = os.path.join(folder, f"{origin}_{destination}_T{advance_days}.json")

    clean = dict(data)

    parameters = dict(clean.get("search_parameters") or {})
    parameters.pop("api_key", None)
    clean["search_parameters"] = parameters

    text = config.redact(json.dumps(clean, ensure_ascii=False))

    try:
        storage.atomic_write_json(json.loads(text), path)
    except storage.FileSaveError:
        pass


def merge_pending_files(logger):
    """Add batches that could not be saved earlier (raw file was locked)."""

    if not os.path.isdir(pending_dir()):
        return 0

    added = 0

    for name in sorted(os.listdir(pending_dir())):

        if not name.endswith(".csv"):
            continue

        path = os.path.join(pending_dir(), name)

        records = storage.read_csv_text(path).to_dict("records")
        added += storage.append_raw_observations(records)

        os.remove(path)

        logger.info("Merged pending batch %s (%d rows).", name, len(records))

    return added


def write_status(result):

    previous = storage.read_json(config.COLLECTION_STATUS_FILE, {}) or {}

    last_successful_search = previous.get("last_successful_search")
    last_successful_search_with_flights = previous.get("last_successful_search_with_flights")
    last_newly_stored = previous.get("last_newly_stored_observation") or previous.get("last_successful_collection")
    last_failed_search = previous.get("last_failed_search")

    has_flights = (
        any(getattr(r, "flight_options", 0) > 0 for r in getattr(result, "requests", []))
        or (result.observations_collected > 0)
        or (result.duplicates_skipped > 0)
    )

    if not result.dry_run:
        if result.successful_requests > 0:
            last_successful_search = result.started_at
            if has_flights:
                last_successful_search_with_flights = result.started_at

        if result.observations_saved > 0:
            last_newly_stored = result.started_at

        if result.failed_requests > 0:
            last_failed_search = result.started_at

    result.last_successful_collection = last_newly_stored or last_successful_search
    result.last_successful_search = last_successful_search
    result.last_successful_search_with_flights = last_successful_search_with_flights
    result.last_newly_stored_observation = last_newly_stored
    result.last_failed_search = last_failed_search

    summary_data = result.summary()
    summary_data["successful_searches"] = result.successful_requests
    summary_data["failed_searches"] = result.failed_requests
    summary_data["new_observations_saved"] = result.observations_saved
    summary_data["repeated_cached_observations"] = result.duplicates_skipped
    summary_data["api_errors"] = result.failed_requests

    status = {
        "latest_run": summary_data,
        "last_successful_search": last_successful_search,
        "last_successful_search_with_flights": last_successful_search_with_flights,
        "last_newly_stored_observation": last_newly_stored,
        "last_failed_search": last_failed_search,
        "last_successful_collection": last_newly_stored or last_successful_search,
        "source": config.SOURCE_LABEL,
        "action_needed": KEY_ACTION if result.key_problem else None,
    }

    storage.atomic_write_json(status, config.COLLECTION_STATUS_FILE)


# ============================================================
# MAIN COLLECTION
# ============================================================

def plan_requests(routes, windows, collection_day):

    plan = []

    for origin, destination in routes:
        for days in windows:
            travel_date = (collection_day + timedelta(days=days)).isoformat()
            plan.append((origin, destination, days, travel_date))

    return plan


def collect(routes=None, windows=None, dry_run=False, max_requests=None,
            session=None, now=None, api_key=None, logger=None,
            sleep=time.sleep):
    """Run one collection. Returns a CollectionResult (never raises for
    request failures; raises MissingApiKeyError if no key is configured)."""

    logger = logger or config.get_logger("collector")

    routes = routes or config.ROUTES
    windows = windows or config.BOOKING_WINDOWS
    max_requests = max_requests or config.MAX_REQUESTS_PER_RUN

    started = now or config.now_local()
    started = started.replace(microsecond=0)

    collection_date = started.strftime("%Y-%m-%d")
    collection_time = started.strftime("%H:%M:%S")
    run_id = storage.make_run_id(collection_date, collection_time)

    result = CollectionResult(
        run_id=run_id,
        started_at=started.strftime("%Y-%m-%d %H:%M:%S"),
        dry_run=dry_run,
    )

    plan = plan_requests(routes, windows, started.date())

    if len(plan) > max_requests:
        result.messages.append(
            f"Plan has {len(plan)} searches but the limit is {max_requests}; "
            f"only the first {max_requests} will be made."
        )
        skipped = plan[max_requests:]
        plan = plan[:max_requests]
    else:
        skipped = []

    result.requests_planned = len(plan)

    logger.info("SerpApi Google Flights collector v%s", COLLECTOR_VERSION)
    logger.info(
        "Run %s: %d routes x %d windows -> %d searches (T+n from %s, %s)",
        run_id, len(routes), len(windows), len(plan), collection_date,
        config.TIMEZONE_NAME,
    )

    if dry_run:
        for origin, destination, days, travel_date in plan:
            logger.info(
                "  would search %s-%s T+%d travel %s",
                origin, destination, days, travel_date,
            )
            result.requests.append(
                RequestResult(origin, destination, days, travel_date)
            )
        result.status = "dry_run"
        result.finished_at = result.started_at
        logger.info("Dry run: no API request was made, no file was changed.")
        return result

    api_key = api_key or config.get_serpapi_key()
    config.register_secret(api_key)

    session = session or requests.Session()

    if config.CHECK_QUOTA_BEFORE_RUN:
        try:
            left = check_quota(session, api_key)
        except SerpApiRequestError as error:
            result.status = "failed"
            result.messages.append(
                f"{error.message} No search was made and stored data is unchanged."
            )
            for item in plan + skipped:
                result.requests.append(RequestResult(
                    *item, status=NETWORK_ERROR, message="Not attempted: no connection"
                ))
            return _finish(result, started, logger)

        if left is None:
            logger.warning("Could not read remaining SerpApi searches; continuing.")
        else:
            logger.info("SerpApi searches left this month: %d", left)

            if left < len(plan):
                result.status = "failed"
                result.messages.append(
                    f"Only {left} SerpApi searches left; {len(plan)} needed. "
                    "No request was made."
                )
                result.key_problem = True
                for item in plan + skipped:
                    request = RequestResult(*item, status=QUOTA_EXCEEDED,
                                            message="Not attempted: quota")
                    result.requests.append(request)
                return _finish(result, started, logger)

    try:
        merge_pending_files(logger)
    except storage.FileSaveError as error:
        logger.warning("Pending batches not merged yet: %s", error)

    raw = storage.load_raw()
    known_snapshots = existing_snapshot_keys(raw, collection_date)

    batch = []
    stop_reason = None
    network_failures = 0

    for position, (origin, destination, days, travel_date) in enumerate(plan):

        request = RequestResult(origin, destination, days, travel_date)
        result.requests.append(request)

        if stop_reason:
            request.status = NOT_ATTEMPTED
            request.message = f"Not attempted: {stop_reason}"
            continue

        if position:
            sleep(config.DELAY_BETWEEN_REQUESTS_SECONDS)

        clock = time.monotonic()
        result.requests_attempted += 1

        try:
            data, request.http_status, request.attempts = fetch_flights(
                session, origin, destination, travel_date, api_key, sleep=sleep
            )

            observations, request.flight_options, request.rejected = (
                extract_observations(
                    data, origin, destination, travel_date, days,
                    run_id, collection_date, collection_time,
                )
            )

            request.search_id = _text(
                (data.get("search_metadata") or {}).get("id")
            )

            save_raw_response(data, run_id, origin, destination, days)

            network_failures = 0

            if observations:
                request.status = SUCCESS
            else:
                request.status = NO_RESULTS
                request.message = "Valid response without usable flights"

            for record in observations:
                key = snapshot_key(record)
                if key in known_snapshots:
                    result.duplicates_skipped += 1
                    continue
                known_snapshots.add(key)
                request.observations.append(record)

            batch.extend(request.observations)

        except SerpApiRequestError as error:
            request.status = error.status
            request.http_status = error.http_status
            request.attempts = error.attempts
            request.message = error.message

            if error.status in FATAL_STATUSES:
                stop_reason = f"{error.status} ({error.message})"
                result.key_problem = True

            if error.status == NETWORK_ERROR:
                network_failures += 1
                if network_failures >= MAX_CONSECUTIVE_NETWORK_ERRORS and not stop_reason:
                    stop_reason = "no connection to serpapi.com"
                    result.messages.append(
                        f"{network_failures} searches in a row could not reach "
                        "serpapi.com, so the run was stopped. Check the internet "
                        "connection. Stored data is unchanged."
                    )
            else:
                network_failures = 0

        request.seconds = round(time.monotonic() - clock, 2)

        log = logger.info if request.status == SUCCESS else logger.warning
        log(
            "%s-%s T+%-2d %s  %-15s options=%d saved=%d %s",
            origin, destination, days, travel_date, request.status,
            request.flight_options, len(request.observations),
            request.message,
        )

    for item in skipped:
        result.requests.append(RequestResult(
            *item, status=NOT_ATTEMPTED, message="Over the per-run limit"
        ))

    result.observations_collected = len(batch)

    if batch:
        try:
            result.observations_saved = storage.append_raw_observations(batch)
        except storage.FileSaveError as error:
            os.makedirs(pending_dir(), exist_ok=True)
            pending = os.path.join(pending_dir(), f"{run_id}.csv")
            storage.atomic_write_csv(
                pd.DataFrame(batch), pending
            )
            result.save_error = (
                f"{error} The {len(batch)} new observations were kept in "
                f"data/pending/{run_id}.csv and will be added on the next run."
            )
            logger.error(result.save_error)

    return _finish(result, started, logger)


def _finish(result, started, logger):

    requests_ = result.requests

    result.successful_requests = sum(r.status == SUCCESS for r in requests_)
    result.no_result_requests = sum(r.status == NO_RESULTS for r in requests_)
    result.failed_requests = sum(
        r.status not in (SUCCESS, NO_RESULTS, NOT_ATTEMPTED) for r in requests_
    )

    result.missing_combinations = [
        f"{config.route_code(r.origin, r.destination)} "
        f"{config.window_label(r.advance_days)} ({r.status})"
        for r in requests_
        if r.status != SUCCESS
    ]

    if result.status != "failed":
        if result.save_error:
            result.status = "failed_to_save"
        elif result.successful_requests == len(requests_) and requests_:
            result.status = "success"
        elif result.successful_requests:
            result.status = "partial"
        else:
            result.status = "failed"

    finished = config.now_local().replace(microsecond=0)

    result.finished_at = finished.strftime("%Y-%m-%d %H:%M:%S")
    result.duration_seconds = round((finished - started).total_seconds(), 1)

    log_rows = [
        {
            "run_id": result.run_id,
            "request_time": result.started_at,
            "origin": r.origin,
            "destination": r.destination,
            "advance_days": r.advance_days,
            "booking_window": config.window_label(r.advance_days),
            "travel_date": r.travel_date,
            "status": r.status,
            "http_status": r.http_status or "",
            "attempts": r.attempts,
            "flight_options": r.flight_options,
            "valid_observations": len(r.observations),
            "rejected_options": json.dumps(r.rejected) if r.rejected else "",
            "saved_observations": len(r.observations),
            "search_id": r.search_id,
            "response_seconds": r.seconds,
            "message": config.redact(r.message),
        }
        for r in requests_
    ]

    try:
        storage.append_csv_rows(log_rows, config.COLLECTION_LOG_FILE, LOG_COLUMNS)
        write_status(result)
    except storage.FileSaveError as error:
        result.messages.append(str(error))
        logger.error("%s", error)

    print_summary(result, logger)

    return result


def print_summary(result, logger):

    logger.info("-" * 60)
    logger.info("COLLECTION SUMMARY (run %s)", result.run_id)
    logger.info("Status:                  %s", result.status.upper())
    logger.info("Requests planned:        %d", result.requests_planned)
    logger.info("Requests attempted:      %d", result.requests_attempted)
    logger.info("Successful requests:     %d", result.successful_requests)
    logger.info("No-result requests:      %d", result.no_result_requests)
    logger.info("Failed requests:         %d", result.failed_requests)
    logger.info("Observations collected:  %d", result.observations_collected)
    logger.info("Observations saved:      %d", result.observations_saved)
    logger.info("Same-day repeats skipped:%d", result.duplicates_skipped)
    logger.info("Duration:                %.1f s", result.duration_seconds)
    logger.info(
        "Last successful collection: %s",
        result.last_successful_collection or "none recorded",
    )

    for item in result.missing_combinations:
        logger.warning("Missing: %s", item)

    for message in result.messages:
        logger.warning("%s", message)

    if result.key_problem:
        logger.error("%s", KEY_ACTION)


# ============================================================
# COMMAND LINE
# ============================================================

def parse_routes(text):

    if not text:
        return None

    routes = []

    for part in text.split(","):
        pieces = part.strip().upper().split("-")
        if len(pieces) != 2 or (pieces[0], pieces[1]) not in config.route_set():
            raise SystemExit(f"Unknown route '{part}'. Use codes from config.py, e.g. DEL-BOM.")
        routes.append((pieces[0], pieces[1]))

    return routes


def parse_windows(text):

    if not text:
        return None

    windows = []

    for part in text.split(","):
        value = part.strip().upper().replace("T+", "")
        if not value.isdigit() or int(value) not in config.BOOKING_WINDOWS:
            raise SystemExit(f"Unknown booking window '{part}'. Allowed: {config.BOOKING_WINDOWS}")
        windows.append(int(value))

    return windows


EXIT_CODES = {
    "success": 0,
    "dry_run": 0,
    "partial": 2,
    "failed": 1,
    "failed_to_save": 1,
}


def main(argv=None):

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--dry-run", action="store_true",
                        help="show planned searches; no API call, no file change")
    parser.add_argument("--routes", help="comma list, e.g. DEL-BOM,BLR-HYD")
    parser.add_argument("--windows", help="comma list, e.g. 1,7,45")
    parser.add_argument("--max-requests", type=int,
                        help=f"cap on searches (default {config.MAX_REQUESTS_PER_RUN})")
    args = parser.parse_args(argv)

    logger = config.get_logger(
        "collector", os.path.join(config.LOG_DIR, "collector.log")
    )

    try:
        result = collect(
            routes=parse_routes(args.routes),
            windows=parse_windows(args.windows),
            dry_run=args.dry_run,
            max_requests=args.max_requests,
            logger=logger,
        )
    except config.MissingApiKeyError as error:
        logger.error("%s", error)
        return 1

    return EXIT_CODES.get(result.status, 1)


if __name__ == "__main__":
    sys.exit(main())
