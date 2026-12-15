"""
DGCA route-selection support and back-testing framework.

Two DIFFERENT kinds of official data are kept apart:

1. Passenger traffic (route selection / optional weights)
   data/dgca/dgca_route_traffic.csv  - DGCA "City pair wise air passenger
   traffic statistics, scheduled domestic services" (monthly), entered
   by you from the official publication. Used to show how important each
   basket route is and, only if present, to build a separately labelled
   traffic-weighted prototype index.

2. Reference fares (validation / back-testing)
   data/dgca/dgca_reference_fares.csv - a legitimate published fare or
   fare-index series. The prototype monthly index is compared with it
   only for matching routes and months.

No DGCA value is ever invented. If a file is missing, the corresponding
part is reported as "pending" in data/backtest_report.json.
Templates (headers only) are written to data/dgca/ on first run.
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


TRAFFIC_COLUMNS = [
    "year", "month", "city_1", "city_2",
    "passengers_city1_to_city2", "passengers_city2_to_city1",
    "source_name", "source_url", "publication_date",
]

REFERENCE_COLUMNS = [
    "period", "route", "value_type", "reference_value", "unit",
    "source_name", "source_url", "publication_date", "notes",
]

VALUE_TYPES = {"average_fare_inr", "index"}

# DGCA tables use city names, the basket uses airport codes
CITY_TO_AIRPORT = {
    "DELHI": "DEL", "NEW DELHI": "DEL",
    "MUMBAI": "BOM", "BOMBAY": "BOM",
    "BENGALURU": "BLR", "BANGALORE": "BLR",
    "KOLKATA": "CCU", "CALCUTTA": "CCU",
    "HYDERABAD": "HYD",
}

def template_paths():

    return (os.path.join(config.DGCA_DIR, "dgca_route_traffic.template.csv"),
            os.path.join(config.DGCA_DIR, "dgca_reference_fares.template.csv"))


def weighted_index_file():

    return os.path.join(config.DATA_DIR, "weighted_prototype_index.csv")


class BacktestError(RuntimeError):
    pass


def _r(value, digits=2):

    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None

    return round(float(value), digits)


def write_templates():

    traffic_template, reference_template = template_paths()

    for path, columns in ((traffic_template, TRAFFIC_COLUMNS),
                          (reference_template, REFERENCE_COLUMNS)):
        if not os.path.exists(path):
            storage.atomic_write_csv(pd.DataFrame(columns=columns), path)


def _check_columns(df, columns, name):

    missing = [c for c in columns if c not in df.columns]

    if missing:
        raise BacktestError(f"{name} is missing columns: {', '.join(missing)}")

    unsourced = df["source_name"].astype(str).str.strip().eq("") | \
        df["source_url"].astype(str).str.strip().eq("")

    if unsourced.any():
        raise BacktestError(
            f"{name}: {int(unsourced.sum())} row(s) have no source_name/source_url. "
            "Every reference value must cite its official publication."
        )


# ============================================================
# 1. PASSENGER TRAFFIC -> ROUTE SHARES / WEIGHTS
# ============================================================

def load_traffic(path=None):

    path = path or config.DGCA_TRAFFIC_FILE

    if not os.path.exists(path):
        return None

    df = pd.read_csv(path, dtype=str, keep_default_na=False)

    if df.empty:
        return None

    _check_columns(df, TRAFFIC_COLUMNS, os.path.basename(path))

    for column in ("passengers_city1_to_city2", "passengers_city2_to_city1"):
        df[column] = pd.to_numeric(df[column].str.replace(",", ""), errors="coerce")

    if df[["passengers_city1_to_city2", "passengers_city2_to_city1"]].isna().any().any():
        raise BacktestError("Traffic file has non-numeric passenger values.")

    df["a"] = df["city_1"].str.strip().str.upper().map(CITY_TO_AIRPORT)
    df["b"] = df["city_2"].str.strip().str.upper().map(CITY_TO_AIRPORT)

    return df


def route_traffic(traffic):
    """Directional passengers for each basket route (sum over the file's months)."""

    rows = []

    for origin, destination in config.ROUTES:

        forward = traffic[(traffic["a"] == origin) & (traffic["b"] == destination)]
        reverse = traffic[(traffic["a"] == destination) & (traffic["b"] == origin)]

        passengers = (
            forward["passengers_city1_to_city2"].sum()
            + reverse["passengers_city2_to_city1"].sum()
        )
        months = len(set(zip(forward["year"], forward["month"])) |
                     set(zip(reverse["year"], reverse["month"])))

        rows.append({
            "route": config.route_code(origin, destination),
            "passengers": int(passengers) if months else None,
            "months": months,
        })

    total = sum(r["passengers"] or 0 for r in rows)

    for row in rows:
        row["basket_share"] = _r(row["passengers"] / total, 4) if total and row["passengers"] else None

    return rows


def weighted_index(shares, daily_path=None):
    """Traffic-weighted geometric mean of daily route indexes."""

    daily_path = daily_path or config.DAILY_INDEX_FILE

    weights = {r["route"]: r["basket_share"] for r in shares if r["basket_share"]}

    if len(weights) != len(config.ROUTES):
        return None

    daily = pd.read_csv(daily_path)
    if "series" in daily.columns:
        daily = daily[daily["series"] == "real"]   # never weight synthetic estimates

    routes = daily[(daily["index_type"] == "route") & daily["price_index"].notna()]

    rows = []

    for period, group in routes.groupby("period"):

        values = dict(zip(group["route"], group["price_index"]))

        if set(values) != set(weights):
            rows.append({"period": period, "price_index": None,
                         "status": "insufficient_data"})
            continue

        log_index = sum(weights[r] * math.log(values[r] / 100) for r in weights)
        rows.append({"period": period, "price_index": _r(100 * math.exp(log_index)),
                     "status": "ok"})

    frame = pd.DataFrame(rows)
    frame = frame.sort_values("period").reset_index(drop=True)
    frame["change_from_base_pct"] = None
    frame["change_from_previous_pct"] = None

    prev = None
    for idx, row in frame.iterrows():
        val = row["price_index"]
        if val is not None and not pd.isna(val):
            frame.at[idx, "change_from_base_pct"] = _r(val - 100)
            if prev is not None:
                frame.at[idx, "change_from_previous_pct"] = _r((val / prev - 1) * 100)
            prev = val

    frame["weighting"] = "DGCA passenger-traffic shares (see backtest_report.json)"
    frame["label"] = "Traffic-weighted PROTOTYPE index (not official)"

    return frame


def compare_with_unweighted(weighted_df, daily_path=None):
    """Compare traffic-weighted daily index with unweighted overall daily index."""

    daily_path = daily_path or config.DAILY_INDEX_FILE

    if not os.path.exists(daily_path) or weighted_df is None or weighted_df.empty:
        return None

    try:
        daily = pd.read_csv(daily_path)
        if "series" in daily.columns:
            daily = daily[daily["series"] == "real"]

        overall = daily[(daily["index_type"] == "overall") & daily["price_index"].notna()]
        merged = pd.merge(
            overall[["period", "price_index"]].rename(columns={"price_index": "unweighted"}),
            weighted_df[weighted_df["price_index"].notna()][["period", "price_index"]].rename(columns={"price_index": "weighted"}),
            on="period",
            how="inner",
        )
        if merged.empty:
            return None

        diff = (merged["weighted"] - merged["unweighted"]).abs()
        n = len(merged)
        corr = _r(np.corrcoef(merged["unweighted"], merged["weighted"])[0, 1], 3) if n >= 3 else None

        return {
            "periods_compared": n,
            "mean_absolute_difference": _r(diff.mean()),
            "max_absolute_difference": _r(diff.max()),
            "correlation": corr,
        }
    except Exception:
        return None


# ============================================================
# 2. REFERENCE FARES -> BACK-TEST
# ============================================================

def load_reference(path=None):

    path = path or config.DGCA_REFERENCE_FILE

    if not os.path.exists(path):
        return None

    df = pd.read_csv(path, dtype=str, keep_default_na=False)

    if df.empty:
        return None

    _check_columns(df, REFERENCE_COLUMNS, os.path.basename(path))

    bad_type = ~df["value_type"].isin(VALUE_TYPES)
    if bad_type.any():
        raise BacktestError(f"value_type must be one of {sorted(VALUE_TYPES)}")

    df["reference_value"] = pd.to_numeric(df["reference_value"], errors="coerce")

    if df["reference_value"].isna().any() or (df["reference_value"] <= 0).any():
        raise BacktestError("reference_value must be a positive number in every row.")

    if not df["period"].str.match(r"^\d{4}-\d{2}$").all():
        raise BacktestError("period must be YYYY-MM (monthly reference data).")

    return df


def compare(reference, monthly_path=None):
    """Compare the monthly prototype index with the reference for matching
    route/month pairs. Reference fares are rebased to the earliest
    overlapping month = 100 so both series share a base."""

    monthly_path = monthly_path or config.MONTHLY_INDEX_FILE

    monthly = pd.read_csv(monthly_path)
    if "series" in monthly.columns:
        monthly = monthly[monthly["series"] == "real"]   # back-test real data only
    monthly = monthly[monthly["index_type"].isin(["route", "overall"]) & monthly["price_index"].notna()]

    results = []
    metrics = []

    for (route, value_type), ref in reference.groupby(["route", "value_type"]):

        proto = monthly[monthly["route"] == route] if route != "ALL" else \
            monthly[monthly["index_type"] == "overall"]

        merged = ref.merge(proto[["period", "price_index"]], on="period", how="inner")
        merged = merged.sort_values("period")

        if merged.empty:
            metrics.append({"route": route, "value_type": value_type, "periods_compared": 0,
                            "status": "no_overlap"})
            continue

        # Rebase both series to the first overlapping month = 100
        ref_base = merged["reference_value"].iloc[0]
        proto_base = merged["price_index"].iloc[0]
        merged["reference_rebased"] = merged["reference_value"] / ref_base * 100
        merged["prototype_rebased"] = merged["price_index"] / proto_base * 100
        merged["difference_points"] = merged["prototype_rebased"] - merged["reference_rebased"]

        for row in merged.itertuples():
            results.append({
                "route": route, "period": row.period, "value_type": value_type,
                "reference_value": row.reference_value,
                "reference_rebased": _r(row.reference_rebased),
                "prototype_index": row.price_index,
                "prototype_rebased": _r(row.prototype_rebased),
                "difference_points": _r(row.difference_points),
                "source_name": row.source_name,
            })

        n = len(merged)
        diff = merged["difference_points"]
        metric = {
            "route": route, "value_type": value_type, "periods_compared": n,
            "first_period": merged["period"].iloc[0], "last_period": merged["period"].iloc[-1],
        }

        if n < 2:
            metric["status"] = "insufficient_overlap"
            metric["note"] = "At least two overlapping months are needed; only the base month overlaps."
        else:
            compared = diff.iloc[1:]   # the base month is 0 by construction
            metric.update(
                status="compared",
                mean_absolute_difference=_r(compared.abs().mean()),
                rmse=_r(math.sqrt((compared ** 2).mean())),
                correlation=_r(np.corrcoef(merged["prototype_rebased"],
                                           merged["reference_rebased"])[0, 1], 3) if n >= 3 else None,
            )

        metrics.append(metric)

    return pd.DataFrame(results), metrics


# ============================================================
# MAIN
# ============================================================

def run(write=True, logger=None):

    logger = logger or config.get_logger("backtest")

    os.makedirs(config.DGCA_DIR, exist_ok=True)

    if write:
        write_templates()

    report = {
        "generated_at": config.now_local().strftime("%Y-%m-%d %H:%M:%S"),
        "route_selection": {"status": "pending"},
        "weighted_prototype_index": {"status": "pending"},
        "backtesting": {"status": "pending"},
    }

    traffic = load_traffic()

    if traffic is None:
        report["route_selection"]["note"] = (
            "No DGCA passenger-traffic file supplied. The five routes remain a "
            "limited sample chosen as major metro city pairs; their traffic "
            "share is not quantified. Supply data/dgca/dgca_route_traffic.csv "
            "(see docs/backtesting.md)."
        )
        report["weighted_prototype_index"]["note"] = "Needs DGCA traffic data; the published index stays unweighted."
    else:
        shares = route_traffic(traffic)
        report["route_selection"] = {
            "status": "available",
            "sources": sorted(set(traffic["source_name"])),
            "periods": sorted({f"{y}-{str(m).zfill(2)}" for y, m in zip(traffic["year"], traffic["month"])}),
            "routes": shares,
        }
        weighted = weighted_index(shares)
        if weighted is None:
            report["weighted_prototype_index"]["note"] = "Traffic missing for at least one basket route."
        else:
            comp_metrics = compare_with_unweighted(weighted)
            report["weighted_prototype_index"] = {
                "status": "available",
                "file": "data/" + os.path.basename(weighted_index_file()),
                "periods": int(len(weighted)),
                "comparison_with_unweighted": comp_metrics,
                "note": (
                    "Sensitivity analysis comparing traffic-weighted prototype index "
                    "with unweighted baseline. This is NOT an external fare back-test."
                ),
            }
            if write:
                storage.atomic_write_csv(weighted, weighted_index_file())

    reference = load_reference()

    if reference is None:
        report["backtesting"]["note"] = (
            "No legitimate reference fare dataset supplied, so the prototype "
            "has NOT been back-tested. Supply data/dgca/dgca_reference_fares.csv "
            "(see docs/backtesting.md)."
        )
        logger.info("Back-testing: PENDING (no reference fare data supplied).")
    else:
        results, metrics = compare(reference)
        compared = [m for m in metrics if m["status"] == "compared"]
        report["backtesting"] = {
            "status": "compared" if compared else "insufficient_overlap",
            "sources": sorted(set(reference["source_name"])),
            "metrics": metrics,
            "note": "Prototype and reference rebased to their first overlapping month = 100.",
        }
        if write:
            storage.atomic_write_csv(results, config.BACKTEST_RESULTS_FILE)
        logger.info("Back-testing: %s (%d series compared)", report["backtesting"]["status"], len(compared))

    if write:
        storage.atomic_write_json(report, config.BACKTEST_REPORT_FILE)

    return report


def main():

    logger = config.get_logger("backtest", os.path.join(config.LOG_DIR, "pipeline.log"))

    try:
        run(logger=logger)
    except (BacktestError, storage.FileSaveError) as error:
        logger.error("%s", error)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
