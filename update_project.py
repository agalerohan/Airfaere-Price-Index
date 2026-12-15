"""
Airfare Price Index - update pipeline.

    SerpApi Google Flights -> collector -> raw CSV -> synthetic gap fill
    (labelled estimates, reference series only) -> cleaning/validation
    -> cleaned CSV -> analysis -> index (daily/weekly/monthly) -> back-test
    -> dashboard/API (reads the files; refresh the browser)

Usage (PowerShell, from the project folder):

    # full update: collect new fares (uses SerpApi quota), then rebuild
    .venv\\Scripts\\python.exe update_project.py

    # rebuild everything from stored data - no SerpApi call, no quota used
    .venv\\Scripts\\python.exe update_project.py --skip-collection

    # validate configuration and show planned searches - nothing changes
    .venv\\Scripts\\python.exe update_project.py --dry-run

Exit codes
    0  every stage succeeded
    1  a required stage failed; later stages were skipped and every
       previously saved output file was left unchanged
    2  collection was only partially successful (some route/window
       searches failed); stored data was still rebuilt
"""

import argparse
import os
import sys
import time

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import config  # noqa: E402
import storage  # noqa: E402
from analysis import analyze_data, calculate_index, clean_data  # noqa: E402
from analysis import backtest  # noqa: E402
from analysis import fill_missing_dates  # noqa: E402
from collectors import serpapi_collector  # noqa: E402


EXIT_OK = 0
EXIT_FAILED = 1
EXIT_PARTIAL = 2


class StageFailed(RuntimeError):
    pass


def run_stage(name, function, logger, results):

    logger.info("=" * 60)
    logger.info("STAGE: %s", name)
    logger.info("=" * 60)

    started = time.monotonic()

    try:
        value = function()
    except (StageFailed,
            clean_data.CleaningError,
            calculate_index.IndexError_,
            analyze_data.AnalysisError,
            backtest.BacktestError,
            fill_missing_dates.FillError,
            storage.FileSaveError,
            config.MissingApiKeyError) as error:
        results.append((name, "failed", str(error)))
        logger.error("Stage '%s' failed: %s", name, error)
        raise StageFailed(name) from error
    except Exception as error:  # unexpected bug: still stop safely
        results.append((name, "failed", f"{type(error).__name__}: {error}"))
        logger.exception("Stage '%s' failed unexpectedly", name)
        raise StageFailed(name) from error

    seconds = time.monotonic() - started
    results.append((name, "ok", f"{seconds:.1f} s"))
    logger.info("Stage '%s' finished in %.1f s", name, seconds)

    return value


# ------------------------------------------------------------
# One pipeline at a time (scheduled task, dashboard button, manual run)
# ------------------------------------------------------------

LOCK_STALE_SECONDS = 2 * 60 * 60


def lock_path():

    return os.path.join(config.DATA_DIR, ".pipeline.lock")


def _pid_alive(pid):
    """True if a process with this id is running (Windows and Linux)."""

    if pid <= 0:
        return False

    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)   # QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return code.value == 259                              # STILL_ACTIVE

    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _lock_is_stale(path):
    """A lock is stale if its process has ended (e.g. the dashboard was
    closed during a collection) or it is older than 2 hours."""

    try:
        if time.time() - os.path.getmtime(path) > LOCK_STALE_SECONDS:
            return True
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        pid = int(text.split("pid=")[1].split()[0])
    except (OSError, ValueError, IndexError):
        return True

    return not _pid_alive(pid)


def acquire_lock():
    """Create the lock file. Returns False if another live run holds it."""

    path = lock_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)

    if os.path.exists(path) and _lock_is_stale(path):
        try:
            os.remove(path)
        except OSError:
            pass

    try:
        handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False

    with os.fdopen(handle, "w") as lock:
        lock.write(f"pid={os.getpid()} started={config.now_local():%Y-%m-%d %H:%M:%S}\n")

    return True


def release_lock():

    try:
        os.remove(lock_path())
    except OSError:
        pass


def pipeline_running():

    path = lock_path()

    return os.path.exists(path) and not _lock_is_stale(path)


def run_pipeline(skip_collection=False, dry_run=False, routes=None,
                 windows=None, max_requests=None, logger=None):
    """Run the pipeline. Returns (exit_code, stage_results).

    Only one non-dry run can happen at a time; a second one exits with
    code 1 and changes nothing."""

    if dry_run:
        return _run_pipeline(skip_collection, dry_run, routes, windows, max_requests, logger)

    logger = logger or config.get_logger(
        "pipeline", os.path.join(config.LOG_DIR, "pipeline.log")
    )

    if not acquire_lock():
        message = "Another update is already running; this run was skipped."
        logger.error("%s", message)
        return EXIT_FAILED, [("lock", "failed", message)]

    try:
        return _run_pipeline(skip_collection, dry_run, routes, windows, max_requests, logger)
    finally:
        release_lock()


def _run_pipeline(skip_collection, dry_run, routes, windows, max_requests, logger):

    logger = logger or config.get_logger(
        "pipeline", os.path.join(config.LOG_DIR, "pipeline.log")
    )

    results = []
    exit_code = EXIT_OK

    logger.info("AIRFARE PRICE INDEX - UPDATE PIPELINE")
    logger.info("Source: %s", config.SOURCE_LABEL)
    logger.info("Project: %s", PROJECT_ROOT)

    if dry_run:
        logger.info("DRY RUN: configuration check only. No API call, no file is changed.")
        logger.info("Routes: %s", ", ".join(config.route_code(o, d) for o, d in config.ROUTES))
        logger.info("Windows: %s", ", ".join(config.window_label(w) for w in config.BOOKING_WINDOWS))
        try:
            config.get_serpapi_key()
            logger.info("SERPAPI_API_KEY: configured (value hidden)")
        except config.MissingApiKeyError as error:
            logger.warning("%s", error)
        logger.info("Raw file schema version: %s", storage.raw_schema_version())
        serpapi_collector.collect(routes=routes, windows=windows, dry_run=True,
                                  max_requests=max_requests, logger=logger)
        return EXIT_OK, [("dry run", "ok", "nothing changed")]

    try:
        if skip_collection:
            logger.info("Collection skipped: rebuilding from stored observations "
                        "(no SerpApi quota used).")
            results.append(("collect", "skipped", "--skip-collection"))
        else:
            collection = run_stage(
                "collect",
                lambda: serpapi_collector.collect(
                    routes=routes, windows=windows,
                    max_requests=max_requests, logger=logger,
                ),
                logger, results,
            )

            if collection.status in ("failed", "failed_to_save"):
                results[-1] = ("collect", "failed", collection.status)
                logger.error(
                    "Collection failed (%s). Downstream stages skipped; stored "
                    "data and outputs are unchanged.", collection.status,
                )
                return EXIT_FAILED, results

            if collection.status == "partial":
                results[-1] = ("collect", "partial",
                               f"{collection.failed_requests + collection.no_result_requests} "
                               "searches without data")
                exit_code = EXIT_PARTIAL

        # Synthetic estimates are recomputed from real data every run, so a
        # new real collection replaces any estimate for the same date.
        run_stage("fill", lambda: fill_missing_dates.fill(logger=logger), logger, results)
        run_stage("clean", lambda: clean_data.clean(logger=logger), logger, results)
        run_stage("analyse", lambda: analyze_data.analyse(logger=logger), logger, results)
        run_stage("index", lambda: calculate_index.calculate(logger=logger), logger, results)
        run_stage("back-test", lambda: backtest.run(logger=logger), logger, results)

    except StageFailed as failed:
        logger.error("Pipeline stopped at stage '%s'. Earlier outputs were kept.", failed)
        print_report(results, logger)
        return EXIT_FAILED, results

    print_report(results, logger)

    return exit_code, results


def print_report(results, logger):

    logger.info("=" * 60)
    logger.info("PIPELINE REPORT")

    for name, status, detail in results:
        logger.info("  %-10s %-8s %s", name, status.upper(), detail)

    summary = storage.read_json(config.ANALYSIS_SUMMARY_FILE, {}) or {}
    counts = summary.get("counts", {})
    coverage = summary.get("coverage", {})
    collection = summary.get("collection", {})

    if counts:
        logger.info("Raw observations:      %s", counts.get("raw_observations"))
        logger.info("Cleaned observations:  %s", counts.get("cleaned_observations"))
        logger.info("Collection dates:      %s", counts.get("collection_dates"))
        logger.info("Route x window cells:  %s of %s with data",
                    coverage.get("cells_with_data"), coverage.get("configured_cells"))
        logger.info("Last successful collection: %s",
                    collection.get("last_successful_collection"))

    meta = storage.read_json(config.INDEX_METADATA_FILE, {}) or {}
    if meta:
        logger.info("Index periods: %s (base date %s)", meta.get("periods"), meta.get("base_date"))

    logger.info("Start the dashboard with:  .venv\\Scripts\\python.exe app.py")


def main(argv=None):

    parser = argparse.ArgumentParser(description="Airfare Price Index update pipeline")
    parser.add_argument("--skip-collection", action="store_true",
                        help="rebuild outputs from stored data without calling SerpApi")
    parser.add_argument("--dry-run", action="store_true",
                        help="check configuration and list planned searches only")
    parser.add_argument("--routes", help="limit collection, e.g. DEL-BOM,BLR-HYD")
    parser.add_argument("--windows", help="limit collection, e.g. 1,7,45")
    parser.add_argument("--max-requests", type=int, help="cap on SerpApi searches")
    args = parser.parse_args(argv)

    code, _ = run_pipeline(
        skip_collection=args.skip_collection,
        dry_run=args.dry_run,
        routes=serpapi_collector.parse_routes(args.routes),
        windows=serpapi_collector.parse_windows(args.windows),
        max_requests=args.max_requests,
    )

    return code


if __name__ == "__main__":
    sys.exit(main())
