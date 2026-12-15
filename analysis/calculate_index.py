"""
Prototype Airfare Price Index - methodology version 2.0.

Input : data/cleaned_airfare_observations.csv
Output: data/daily_airfare_price_index.csv
        data/weekly_airfare_price_index.csv
        data/monthly_airfare_price_index.csv
        data/airfare_price_index.csv     (all three frequencies combined)
        data/index_metadata.json         (base period, basket, method)

Method (full explanation in docs/index_methodology.md)

1. Elementary cell = one route x one booking window (e.g. DEL-BOM T+7).
2. Representative fare of a cell
     daily   : median total fare of that day's deduplicated observations
               (needs config.MIN_OBSERVATIONS_PER_CELL observations)
     weekly  : median of the cell's daily representative fares in the
               ISO week (Monday-Sunday)
     monthly : median of the cell's daily representative fares in the
               calendar month
3. Cell index      = current representative fare / base representative fare x 100
4. Aggregates (route, booking window, overall) are UNWEIGHTED geometric
   means (Jevons) of the cell relatives over the fixed base basket. This
   equals  geometric-mean fare now / geometric-mean fare in base x 100
   for the matched cells, so the simple formula
     Index = Current Representative Fare / Base Representative Fare x 100
   holds with "representative fare" = geometric mean of cell medians.
5. Base basket = cells that have a representative fare in the base
   period. Cells without base data (e.g. T+45 before it was collected)
   are reported with status "no_base_data" and are not in any aggregate.
6. Coverage: aggregates need >= config.MIN_BASKET_COVERAGE of their
   basket cells; otherwise status "insufficient_data" and no value.
   Coverage below 100 % is flagged "partial_coverage".

The index is an academic prototype. It is unweighted (no credible route
weights are configured) and is NOT an official CPI or government index.
"""

import math
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import storage  # noqa: E402


FREQUENCIES = ("daily", "weekly", "monthly")

def frequency_file(frequency):

    return {
        "daily": config.DAILY_INDEX_FILE,
        "weekly": config.WEEKLY_INDEX_FILE,
        "monthly": config.MONTHLY_INDEX_FILE,
    }[frequency]

SERIES = ("real", "reference")

SERIES_LABELS = {
    "real": "Real SerpApi observations only",
    "reference": "Continuous reference index including synthetic interpolated estimates (not live data)",
}

INDEX_COLUMNS = [
    "series",
    "frequency",
    "period",
    "period_start",
    "period_end",
    "index_type",
    "route",
    "origin",
    "destination",
    "advance_days",
    "booking_window",
    "representative_fare",
    "base_representative_fare",
    "price_index",
    "change_from_base_pct",
    "change_from_previous_pct",
    "observation_count",
    "synthetic_observation_count",
    "days_with_data",
    "synthetic_days",
    "synthetic_share",
    "cells_covered",
    "cells_in_basket",
    "coverage_ratio",
    "status",
    "base_period",
    "aggregation",
    "weighting",
    "currency",
    "methodology_version",
    "calculated_at",
]

INDEX_TYPES = ("overall", "route", "advance_window", "route_advance")


class IndexError_(RuntimeError):
    """Index cannot be calculated; existing outputs are unchanged."""


# ============================================================
# PERIODS
# ============================================================

def period_of(dates, frequency):
    """Series of dates -> (period label, period start, period end)."""

    dates = pd.to_datetime(dates)

    if frequency == "daily":
        start = dates
        end = dates
        label = dates.dt.strftime("%Y-%m-%d")

    elif frequency == "weekly":
        start = dates - pd.to_timedelta(dates.dt.weekday, unit="D")
        end = start + pd.Timedelta(days=6)
        iso = dates.dt.isocalendar()
        label = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)

    elif frequency == "monthly":
        start = dates.dt.to_period("M").dt.start_time
        end = dates.dt.to_period("M").dt.end_time.dt.normalize()
        label = dates.dt.strftime("%Y-%m")

    else:
        raise ValueError(f"Unknown frequency {frequency}")

    return label, start.dt.strftime("%Y-%m-%d"), end.dt.strftime("%Y-%m-%d")


# ============================================================
# REPRESENTATIVE FARES PER CELL
# ============================================================

def is_synthetic(obs):

    if "data_type" not in obs.columns:
        return pd.Series(False, index=obs.index)

    return obs["data_type"] == storage.SYNTHETIC_DATA_TYPE


def daily_cells(obs, min_obs=None, series="real"):
    """Median fare per collection date x route x window.

    series "real": real observations only (synthetic rows ignored).
    series "reference": real cells plus synthetic estimate cells for
    (date, route, window) combinations that have no real data.
    """

    min_obs = config.MIN_OBSERVATIONS_PER_CELL if min_obs is None else min_obs
    keys = ["collection_date", "origin", "destination", "advance_days"]

    synthetic = is_synthetic(obs)

    grouped = (
        obs[~synthetic].groupby(keys)["total_fare"]
        .agg(representative_fare="median", observation_count="count")
        .reset_index()
    )
    grouped["synthetic_count"] = 0
    grouped["enough"] = grouped["observation_count"] >= min_obs

    if series == "reference" and synthetic.any():
        estimates = (
            obs[synthetic].groupby(keys)["total_fare"]
            .agg(representative_fare="median", synthetic_count="count")
            .reset_index()
        )
        estimates["observation_count"] = 0
        estimates["enough"] = True
        real_keys = set(map(tuple, grouped[keys].astype(str).values))
        estimates = estimates[[tuple(k) not in real_keys for k in estimates[keys].astype(str).values]]
        grouped = pd.concat([grouped, estimates[grouped.columns]], ignore_index=True)

    return grouped


def period_cells(daily, frequency):
    """Representative fare per period x cell from the daily cell medians."""

    valid = daily[daily["enough"]].copy()

    if valid.empty:
        return pd.DataFrame(columns=[
            "period", "period_start", "period_end", "origin", "destination",
            "advance_days", "representative_fare", "observation_count",
            "synthetic_count", "days_with_data", "synthetic_days",
        ])

    label, start, end = period_of(valid["collection_date"], frequency)

    valid["period"] = label.values
    valid["period_start"] = start.values
    valid["period_end"] = end.values
    valid["is_synthetic_day"] = (valid["synthetic_count"] > 0).astype(int)

    return (
        valid.groupby(
            ["period", "period_start", "period_end", "origin", "destination",
             "advance_days"]
        )
        .agg(
            representative_fare=("representative_fare", "median"),
            observation_count=("observation_count", "sum"),
            synthetic_count=("synthetic_count", "sum"),
            days_with_data=("collection_date", "nunique"),
            synthetic_days=("is_synthetic_day", "sum"),
        )
        .reset_index()
    )


def base_period_label(frequency, base_date):

    label, _, _ = period_of(pd.Series([base_date]), frequency)

    return label.iloc[0]


def choose_base_date(daily):
    """Configured BASE_DATE, or first date with every basket cell present."""

    if config.BASE_DATE:
        return config.BASE_DATE

    expected = len(config.ROUTES) * len(
        [w for w in config.BOOKING_WINDOWS if w in set(daily["advance_days"])]
    )

    counts = daily[daily["enough"]].groupby("collection_date").size()
    complete = counts[counts >= expected]

    if complete.empty:
        raise IndexError_(
            "No collection date has data for every route x window cell, so "
            "no base period can be chosen. Set BASE_DATE in config.py."
        )

    return complete.index.min()


# ============================================================
# INDEX CALCULATION
# ============================================================

def geometric_mean(values):

    values = [v for v in values if v and v > 0]

    if not values:
        return None

    return float(math.exp(np.mean(np.log(values))))


def _round(value, digits=2):

    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None

    return round(float(value), digits)


def calculate_frequency(obs, frequency, base_date, calculated_at, daily=None, series="real",
                        base_daily=None):
    """All index rows for one frequency and series.

    base_daily: daily cells that define the base period. The reference
    series passes the REAL cells, so its base is always the real base
    period (synthetic estimates never enter the base).
    """

    daily = daily_cells(obs, series=series) if daily is None else daily
    cells = period_cells(daily, frequency)
    base_cells = cells if base_daily is None else period_cells(base_daily, frequency)

    base_label = base_period_label(frequency, base_date)

    base = base_cells[base_cells["period"] == base_label]

    if base.empty:
        raise IndexError_(
            f"No data in the {frequency} base period {base_label}. "
            "Check BASE_DATE in config.py."
        )

    base_fares = {
        (row.origin, row.destination, int(row.advance_days)): row.representative_fare
        for row in base.itertuples()
    }

    configured = [
        (origin, destination, days)
        for origin, destination in config.ROUTES
        for days in config.BOOKING_WINDOWS
    ]

    basket = [cell for cell in configured if cell in base_fares]

    groups = {
        "overall": {("ALL", "ALL", "ALL"): basket},
        "route": {
            (o, d, "ALL"): [c for c in basket if (c[0], c[1]) == (o, d)]
            for o, d in config.ROUTES
        },
        "advance_window": {
            ("ALL", "ALL", w): [c for c in basket if c[2] == w]
            for w in config.BOOKING_WINDOWS
        },
    }

    periods = (
        cells[["period", "period_start", "period_end"]]
        .drop_duplicates()
        .sort_values("period_start")
        .itertuples(index=False)
    )

    lookup = {
        (row.period, row.origin, row.destination, int(row.advance_days)): row
        for row in cells.itertuples()
    }

    common = {
        "series": series,
        "frequency": frequency,
        "base_period": base_label,
        "weighting": "unweighted",
        "currency": "INR",
        "methodology_version": config.METHODOLOGY_VERSION,
        "calculated_at": calculated_at,
    }

    rows = []

    for period in periods:

        base_row = {
            **common,
            "period": period.period,
            "period_start": period.period_start,
            "period_end": period.period_end,
        }

        # ---- route x window cells -------------------------------
        for cell in configured:

            data = lookup.get((period.period, *cell))
            base_fare = base_fares.get(cell)

            row = dict(base_row)
            row.update(_dimension("route_advance", *cell))
            row["aggregation"] = "median of observations" if frequency == "daily" \
                else "median of daily cell medians"
            row["cells_in_basket"] = 1 if cell in basket else 0

            if data is None:
                if base_fare is None:
                    continue
                row.update(status="missing", cells_covered=0, coverage_ratio=0.0,
                           base_representative_fare=_round(base_fare))
                rows.append(row)
                continue

            row["representative_fare"] = _round(data.representative_fare)
            row["observation_count"] = int(data.observation_count)
            row["synthetic_observation_count"] = int(data.synthetic_count)
            row["days_with_data"] = int(data.days_with_data)
            row["synthetic_days"] = int(data.synthetic_days)
            row["synthetic_share"] = _round(data.synthetic_days / data.days_with_data, 3)
            row["cells_covered"] = 1

            if base_fare is None:
                row.update(status="no_base_data", coverage_ratio=None)
            else:
                index = data.representative_fare / base_fare * 100
                row.update(
                    base_representative_fare=_round(base_fare),
                    price_index=_round(index),
                    change_from_base_pct=_round(index - 100),
                    coverage_ratio=1.0,
                    status="ok",
                )

            rows.append(row)

        # ---- aggregates -----------------------------------------
        for index_type, members in groups.items():
            for key, member_cells in members.items():

                row = dict(base_row)
                row.update(_dimension(index_type, *key))
                row["aggregation"] = "geometric mean (Jevons) of cell relatives"
                row["cells_in_basket"] = len(member_cells)

                if not member_cells:
                    row.update(status="no_base_data", cells_covered=0)
                    rows.append(row)
                    continue

                present = [
                    c for c in member_cells if (period.period, *c) in lookup
                ]

                coverage = len(present) / len(member_cells)

                row["cells_covered"] = len(present)
                row["coverage_ratio"] = _round(coverage, 3)
                row["observation_count"] = int(sum(
                    lookup[(period.period, *c)].observation_count for c in present
                ))
                row["days_with_data"] = int(max(
                    [lookup[(period.period, *c)].days_with_data for c in present] or [0]
                ))
                row["synthetic_observation_count"] = int(sum(
                    lookup[(period.period, *c)].synthetic_count for c in present
                ))
                cell_days = sum(lookup[(period.period, *c)].days_with_data for c in present)
                row["synthetic_days"] = int(sum(
                    lookup[(period.period, *c)].synthetic_days for c in present
                ))
                row["synthetic_share"] = _round(row["synthetic_days"] / cell_days, 3) if cell_days else None

                if not present or coverage < config.MIN_BASKET_COVERAGE:
                    row["status"] = "insufficient_data"
                    rows.append(row)
                    continue

                current = geometric_mean(
                    [lookup[(period.period, *c)].representative_fare for c in present]
                )
                base_value = geometric_mean([base_fares[c] for c in present])
                index = current / base_value * 100

                row.update(
                    representative_fare=_round(current),
                    base_representative_fare=_round(base_value),
                    price_index=_round(index),
                    change_from_base_pct=_round(index - 100),
                    status="ok" if coverage == 1 else "partial_coverage",
                )

                rows.append(row)

    frame = pd.DataFrame(rows)

    for column in INDEX_COLUMNS:
        if column not in frame.columns:
            frame[column] = None

    frame = frame[INDEX_COLUMNS]

    add_previous_change(frame)

    order = {name: i for i, name in enumerate(INDEX_TYPES)}

    frame["_order"] = frame["index_type"].map(order)
    frame["_days"] = pd.to_numeric(frame["advance_days"], errors="coerce").fillna(-1)

    for column in ["observation_count", "synthetic_observation_count", "days_with_data",
                   "synthetic_days", "cells_covered", "cells_in_basket"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")

    return (
        frame.sort_values(["period_start", "_order", "route", "_days"], kind="stable")
        .drop(columns=["_order", "_days"])
        .reset_index(drop=True)
    )


def _dimension(index_type, origin, destination, days):

    return {
        "index_type": index_type,
        "origin": origin,
        "destination": destination,
        "route": "ALL" if origin == "ALL" else config.route_code(origin, destination),
        "advance_days": days,
        "booking_window": "ALL" if days == "ALL" else config.window_label(days),
    }


def add_previous_change(frame):
    """% change against the previous period of the same series (if both exist)."""

    frame["change_from_previous_pct"] = None

    keys = ["series", "index_type", "route", "booking_window"]

    for _, series in frame.groupby(keys, sort=False):

        series = series.sort_values("period_start")
        previous = None

        for position, value in zip(series.index, series["price_index"]):

            if value is not None and not pd.isna(value):
                if previous:
                    frame.at[position, "change_from_previous_pct"] = _round(
                        (value / previous - 1) * 100
                    )
                previous = value


# ============================================================
# MAIN
# ============================================================

def load_cleaned(path=None):

    path = path or config.CLEANED_FILE

    if not os.path.exists(path):
        raise IndexError_(f"Cleaned file not found: {path}. Run the cleaning step first.")

    obs = pd.read_csv(path, dtype={"collection_date": str, "data_type": str})

    required = {"collection_date", "origin", "destination", "advance_days",
                "total_fare", "currency"}

    missing = required - set(obs.columns)

    if missing:
        raise IndexError_("Cleaned file is missing columns: " + ", ".join(sorted(missing)))

    obs = obs[obs["currency"].isin(config.ACCEPTED_CURRENCIES)]
    obs = obs[pd.to_numeric(obs["total_fare"], errors="coerce") > 0]

    if obs.empty:
        raise IndexError_("No valid cleaned observations; the index was not recalculated.")

    obs["advance_days"] = obs["advance_days"].astype(int)

    return obs


def calculate(cleaned_path=None, write=True, logger=None):
    """Calculate all frequencies. Returns {frequency: DataFrame, 'metadata': dict}."""

    cleaned_path = cleaned_path or config.CLEANED_FILE

    logger = logger or config.get_logger("index")

    obs = load_cleaned(cleaned_path)

    calculated_at = config.now_local().strftime("%Y-%m-%d %H:%M:%S")

    daily = daily_cells(obs, series="real")
    base_date = choose_base_date(daily)

    reference_daily = daily_cells(obs, series="reference")

    results = {}

    for frequency in FREQUENCIES:
        results[frequency] = pd.concat([
            calculate_frequency(obs, frequency, base_date, calculated_at,
                                daily=daily, series="real"),
            calculate_frequency(obs, frequency, base_date, calculated_at,
                                daily=reference_daily, series="reference", base_daily=daily),
        ], ignore_index=True)

    daily_index = results["daily"]
    daily_index = daily_index[daily_index["series"] == "real"]
    base_rows = daily_index[daily_index["period"] == base_period_label("daily", base_date)]
    basket = base_rows[
        (base_rows["index_type"] == "route_advance") & (base_rows["status"] == "ok")
    ]

    configured = {
        f"{config.route_code(o, d)} {config.window_label(w)}"
        for o, d in config.ROUTES
        for w in config.BOOKING_WINDOWS
    }
    in_basket = {f"{r} {w}" for r, w in zip(basket["route"], basket["booking_window"])}

    metadata = {
        "methodology_version": config.METHODOLOGY_VERSION,
        "calculated_at": calculated_at,
        "source": config.SOURCE_LABEL,
        "formula": "Index = Current Representative Fare / Base Representative Fare x 100",
        "base_date": base_date,
        "base_periods": {f: base_period_label(f, base_date) for f in FREQUENCIES},
        "base_index": 100,
        "cell_definition": "route x booking window (one-way economy, INR total fare)",
        "cell_representative_fare": {
            "daily": "median of the day's deduplicated observations",
            "weekly": "median of daily cell medians in the ISO week (Mon-Sun)",
            "monthly": "median of daily cell medians in the calendar month",
        },
        "aggregation": "unweighted geometric mean (Jevons) of cell relatives over the fixed base basket",
        "weighting": "unweighted - no credible route weights configured",
        "min_observations_per_cell": config.MIN_OBSERVATIONS_PER_CELL,
        "min_basket_coverage": config.MIN_BASKET_COVERAGE,
        "basket_cells": sorted(in_basket),
        "cells_without_base_data": sorted(configured - in_basket),
        "routes": [config.route_code(o, d) for o, d in config.ROUTES],
        "booking_windows": [config.window_label(w) for w in config.BOOKING_WINDOWS],
        "collection_dates": sorted(obs.loc[~is_synthetic(obs), "collection_date"].unique().tolist()),
        "observations_used": int((~is_synthetic(obs)).sum()),
        "synthetic_estimates_available": int(is_synthetic(obs).sum()),
        "first_real_collection": min(obs.loc[~is_synthetic(obs), "collection_date"]),
        "series": SERIES_LABELS,
        "synthetic_method": (
            "Missing (date, route, window) cells between real collection dates are "
            "filled by linear interpolation of the neighbouring real daily medians; "
            "before the first / after the last real date of a cell the nearest real "
            "median is carried flat ("
            + ("no day limit" if config.SYNTHETIC_MAX_NEAREST_DAYS is None
               else f"at most {config.SYNTHETIC_MAX_NEAREST_DAYS} days")
            + "); days before the first real collection are pre-collection estimates. Used only in the "
            "'reference' series; the 'real' series ignores them."
        ),
        "periods": {
            f: {series: int(results[f].loc[results[f]["series"] == series, "period"].nunique())
                for series in SERIES}
            for f in FREQUENCIES
        },
        "disclaimer": (
            "Academic prototype based on Google Flights data accessed through "
            "SerpApi for five domestic routes. Not an official Consumer Price "
            "Index and not adopted by any government agency."
        ),
    }

    results["metadata"] = metadata

    if write:
        for frequency in FREQUENCIES:
            storage.atomic_write_csv(results[frequency], frequency_file(frequency))

        combined = pd.concat([results[f] for f in FREQUENCIES], ignore_index=True)
        storage.atomic_write_csv(combined, config.INDEX_FILE)
        storage.atomic_write_json(metadata, config.INDEX_METADATA_FILE)

    log_summary(results, logger)

    return results


def log_summary(results, logger):

    meta = results["metadata"]

    logger.info("Base date %s (weekly %s, monthly %s); basket %d cells",
                meta["base_date"], meta["base_periods"]["weekly"],
                meta["base_periods"]["monthly"], len(meta["basket_cells"]))

    if meta["cells_without_base_data"]:
        logger.warning("Cells outside the basket (no base data): %s",
                       ", ".join(meta["cells_without_base_data"]))

    for frequency in FREQUENCIES:
        for series in SERIES:
            overall = results[frequency]
            overall = overall[(overall["index_type"] == "overall") & (overall["series"] == series)]
            values = ", ".join(
                f"{p}={'n/a' if pd.isna(v) else v}{'*' if share else ''}"
                for p, v, share in zip(overall["period"], overall["price_index"],
                                       overall["synthetic_share"].fillna(0))
            )
            logger.info("%-7s %-9s overall: %s", frequency, series, values)

    logger.info("(* = includes synthetic estimates; reference series only, not live data)")


def main():

    logger = config.get_logger("index", os.path.join(config.LOG_DIR, "pipeline.log"))

    try:
        calculate(logger=logger)
    except (IndexError_, storage.FileSaveError) as error:
        logger.error("%s", error)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
