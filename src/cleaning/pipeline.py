"""Reproducible data cleaning, normalization, cost integration, and DuckDB build."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src import config
from src.ingestion.loader import RawDataset, inspect_raw_schemas, load_raw_dataset


@dataclass(frozen=True)
class CleanResult:
    orders_clean: pd.DataFrame
    delivered_orders: pd.DataFrame
    refunds: pd.DataFrame
    cancelled_orders: pd.DataFrame
    store_nights: pd.DataFrame
    experiment_users: pd.DataFrame
    stores: pd.DataFrame
    customers: pd.DataFrame
    riders: pd.DataFrame
    rider_cost_by_hour: pd.DataFrame
    cost_sheet: dict[str, Any]
    dq_summary: dict[str, Any]


def is_utc_timestamp_str(series: pd.Series) -> pd.Series:
    """Detect raw timestamp strings stamped in UTC (ISO-8601 ending in 'Z' or '+00:00')."""
    s = series.astype(str).str.strip()
    return s.str.endswith("Z") | s.str.endswith("+00:00")


def parse_timestamps_to_ist(created_at: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Convert mixed UTC ('...Z') and IST naive timestamp strings to tz-aware IST.

    Returns (ts_ist, is_utc_raw).
    """
    is_utc = is_utc_timestamp_str(created_at)
    ts_ist = pd.Series(pd.NaT, index=created_at.index, dtype=f"datetime64[us, {config.TIMEZONE_IST}]")

    if is_utc.any():
        parsed_utc = pd.to_datetime(created_at.loc[is_utc], utc=True, format="ISO8601")
        ts_ist.loc[is_utc] = parsed_utc.dt.tz_convert(config.TIMEZONE_IST)
    if (~is_utc).any():
        parsed_ist = pd.to_datetime(created_at.loc[~is_utc], format="mixed")
        ts_ist.loc[~is_utc] = parsed_ist.dt.tz_localize(config.TIMEZONE_IST)

    if ts_ist.isna().any():
        bad = int(ts_ist.isna().sum())
        raise ValueError(f"Failed to parse {bad} timestamps to IST")

    return ts_ist, is_utc


def classify_night_flag(ts_ist: pd.Series) -> pd.Series:
    """Night = 00:00 IST inclusive to 04:00 IST exclusive (hour in {0, 1, 2, 3})."""
    hours = ts_ist.dt.hour
    return (hours >= config.NIGHT_START_HOUR) & (hours < config.NIGHT_END_HOUR)


def classify_since_launch(ts_ist: pd.Series) -> pd.Series:
    """Since launch = orders placed on or after 2026-09-28 00:00:00 IST."""
    launch_ts = pd.Timestamp(config.LAUNCH_DATE_IST_STR, tz=config.TIMEZONE_IST)
    return ts_ist >= launch_ts


def normalize_city_names(city_series: pd.Series) -> pd.Series:
    """Normalize city spellings/case/abbreviations to canonical names."""
    normalized = city_series.astype(str).str.strip().str.lower().map(config.CITY_CANONICAL_MAP)
    if normalized.isna().any():
        unknown = sorted(city_series.loc[normalized.isna()].astype(str).unique().tolist())
        raise ValueError(f"Unknown city values encountered during normalization: {unknown}")
    return normalized


def build_store_night_spine(
    stores: pd.DataFrame,
    delivered_since_launch: pd.DataFrame,
    night_store_cost: float,
) -> pd.DataFrame:
    """Create complete store x night spine for ALL night-enabled stores and ALL dates since launch.

    Explicitly includes zero-order store-nights so fixed store costs are never omitted.
    """
    night_stores = stores.loc[stores["night_enabled"].astype(bool), ["store_id", "city"]].copy()
    night_stores = night_stores.rename(columns={"city": "city_clean"})

    if delivered_since_launch.empty:
        return pd.DataFrame(columns=[
            "store_id", "city_clean", "date_ist", "night_orders",
            "store_cost_inr", "allocated_cost_per_order", "is_zero_order",
        ])

    min_date = pd.Timestamp(config.LAUNCH_DATE_IST_STR).date()
    max_date = delivered_since_launch["date_ist"].max()
    all_dates = [d.date() for d in pd.date_range(min_date, max_date, freq="D")]

    spine = (
        pd.MultiIndex.from_product(
            [night_stores["store_id"].tolist(), all_dates],
            names=["store_id", "date_ist"],
        )
        .to_frame(index=False)
        .merge(night_stores, on="store_id", how="left")
    )

    night_counts = (
        delivered_since_launch.loc[delivered_since_launch["is_night"]]
        .groupby(["store_id", "date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_refunds=("refund_amt", "sum"),
            night_net_rev=("net_revenue", "sum"),
            night_rider_cost=("rider_cost_per_order", "sum"),
            night_packaging_cost=("packaging_cost", "sum"),
        )
    )

    spine = spine.merge(night_counts, on=["store_id", "date_ist"], how="left")
    for col in [
        "night_orders", "night_gmv", "night_refunds",
        "night_net_rev", "night_rider_cost", "night_packaging_cost",
    ]:
        spine[col] = spine[col].fillna(0.0)
    spine["night_orders"] = spine["night_orders"].astype(int)
    spine["store_cost_inr"] = float(night_store_cost)
    spine["is_zero_order"] = spine["night_orders"] == 0
    spine["allocated_cost_per_order"] = np.where(
        spine["night_orders"] > 0,
        spine["store_cost_inr"] / spine["night_orders"],
        np.nan,
    )
    spine["store_night_cm"] = (
        spine["night_net_rev"]
        - spine["night_rider_cost"]
        - spine["night_packaging_cost"]
        - spine["store_cost_inr"]
    )
    return spine.sort_values(["date_ist", "city_clean", "store_id"]).reset_index(drop=True)


def clean_dataset(raw: RawDataset) -> CleanResult:
    """Execute full cleaning, normalization, refund reconciliation, and cost integration."""
    orders = raw.orders.copy()
    raw_row_count = int(len(orders))

    # 1. City spelling audit before normalization
    raw_city_counts = {str(k): int(v) for k, v in orders["city"].value_counts(dropna=False).items()}
    orders["city_clean"] = normalize_city_names(orders["city"])
    city_spelling_fixes = int((orders["city"] != orders["city_clean"]).sum())

    # 2. Timestamp normalization: mixed UTC ('Z') and IST -> tz-aware IST
    ts_ist, is_utc_raw = parse_timestamps_to_ist(orders["created_at"])
    orders["ts_ist"] = ts_ist
    orders["is_utc_raw"] = is_utc_raw
    utc_raw_row_count = int(is_utc_raw.sum())
    ist_raw_row_count = raw_row_count - utc_raw_row_count

    # Create naive IST timestamp for clean DuckDB/Parquet storage without local-tz ambiguity
    orders["created_at_ist"] = orders["ts_ist"].dt.tz_localize(None)
    orders["date_ist"] = orders["created_at_ist"].dt.date
    orders["hour_ist"] = orders["created_at_ist"].dt.hour.astype(int)
    orders["is_night"] = classify_night_flag(orders["ts_ist"])
    orders["period"] = np.where(orders["is_night"], "Night", "Day")
    orders["since_launch"] = classify_since_launch(orders["ts_ist"])

    # Week number from dataset start (2026-08-03 IST)
    start_date = pd.Timestamp("2026-08-03")
    orders["week_num"] = ((orders["created_at_ist"] - start_date).dt.days // 7 + 1).astype(int)
    orders["day_of_week"] = orders["created_at_ist"].dt.day_name()

    # 3. Duplicate detection & removal (prefer canonical 'app' IST record when both exist)
    exact_full_duplicates = int(orders.duplicated().sum())
    dedup_sorted = orders.sort_values(
        by=["order_id", "source_system"],
        ascending=[True, True],  # 'app' sorts before 'legacy_pos'
        kind="mergesort",
    )
    # Audit how many duplicate pairs crossed app/legacy_pos
    dup_order_mask = dedup_sorted.duplicated(subset=["order_id"], keep="first")
    duplicate_rows_removed = int(dup_order_mask.sum())
    cross_source_duplicates = int(
        (dedup_sorted.groupby("order_id")["source_system"].nunique() > 1).sum()
    )
    deduped = dedup_sorted.loc[~dup_order_mask].copy()

    # 4. Test order identification & removal
    test_rows_in_raw = int(orders["is_test"].astype(bool).sum())
    test_rows_removed_after_dedup = int(deduped["is_test"].astype(bool).sum())
    dup_rows_among_non_test = int(
        (~orders["is_test"].astype(bool)).sum() - (~deduped["is_test"].astype(bool)).sum()
    )
    orders_clean = deduped.loc[~deduped["is_test"].astype(bool)].copy()

    # Audit status breakdown after cleaning
    clean_status_counts = {str(k): int(v) for k, v in orders_clean["status"].value_counts().items()}

    # 5. Split statuses: DELIVERED, REFUNDED, CANCELLED
    delivered = orders_clean.loc[orders_clean["status"] == "DELIVERED"].copy()
    refunds = orders_clean.loc[orders_clean["status"] == "REFUNDED"].copy()
    cancelled = orders_clean.loc[orders_clean["status"] == "CANCELLED"].copy()

    # 6. Refund reconciliation: link negative REFUNDED rows via base order_id (strip '-R')
    refunds["orig_order_id"] = refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    refund_lookup = delivered[[
        "order_id", "city_clean", "store_id", "is_night", "period",
        "since_launch", "date_ist", "hour_ist", "gmv", "created_at_ist",
    ]].rename(columns={
        "order_id": "orig_order_id",
        "city_clean": "orig_city",
        "store_id": "orig_store_id",
        "is_night": "orig_is_night",
        "period": "orig_period",
        "since_launch": "orig_since_launch",
        "date_ist": "orig_date_ist",
        "hour_ist": "orig_hour_ist",
        "gmv": "orig_gmv",
        "created_at_ist": "orig_created_at_ist",
    })
    refunds = refunds.merge(refund_lookup, on="orig_order_id", how="left")
    unmatched_refunds = int(refunds["orig_created_at_ist"].isna().sum())
    if unmatched_refunds > 0:
        raise ValueError(f"Found {unmatched_refunds} refund rows that do not match a clean delivered order")

    refunds["refund_amt"] = -refunds["gmv"].astype(float)
    refunds["refund_ratio"] = refunds["refund_amt"] / refunds["orig_gmv"].astype(float)
    refund_cross_period = int((refunds["is_night"] != refunds["orig_is_night"]).sum())
    refund_cross_launch = int((refunds["since_launch"] != refunds["orig_since_launch"]).sum())

    # Aggregate refunds onto delivered orders (no row duplication)
    refund_agg = (
        refunds.groupby("orig_order_id", as_index=False)
        .agg(
            refund_gmv_neg=("gmv", "sum"),
            refund_count=("order_id", "count"),
        )
        .rename(columns={"orig_order_id": "order_id"})
    )
    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["refund_gmv_neg"] = delivered["refund_gmv_neg"].fillna(0.0).astype(float)
    delivered["refund_count"] = delivered["refund_count"].fillna(0).astype(int)
    delivered["refund_amt"] = -delivered["refund_gmv_neg"]
    delivered["is_refunded"] = delivered["refund_count"] > 0
    delivered["net_gmv"] = delivered["gmv"].astype(float) + delivered["refund_gmv_neg"]

    # 7. Operational flags & cost integration
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]
    delivered["delay_minutes"] = delivered["delivered_minutes"] - delivered["promised_minutes"]

    rider_cost_df = raw.rider_cost_by_hour.copy()
    rider_cost_df["hour"] = rider_cost_df["hour"].astype(int)
    rider_cost_df["rider_cost_per_order"] = rider_cost_df["rider_cost_per_order"].astype(float)
    delivered = delivered.merge(
        rider_cost_df.rename(columns={"hour": "hour_ist"}),
        on="hour_ist",
        how="left",
    )
    missing_rider_costs = int(delivered["rider_cost_per_order"].isna().sum())
    if missing_rider_costs > 0:
        raise ValueError(f"Missing rider costs for {missing_rider_costs} delivered orders")

    stores_clean = raw.stores.copy()
    stores_clean["city_clean"] = normalize_city_names(stores_clean["city"])
    stores_clean["night_enabled"] = stores_clean["night_enabled"].astype(bool)
    delivered = delivered.merge(
        stores_clean[["store_id", "night_enabled"]],
        on="store_id",
        how="left",
    )

    # Experiment group join (left join; all clean customers are assigned)
    exp_raw = raw.experiment_assignment.copy()
    delivered = delivered.merge(
        exp_raw[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
    )

    # Cost sheet formulas (exact spec from cost_sheet.json)
    gm_rate = float(raw.cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(raw.cost_sheet["packaging_cost_per_order"])
    store_night_cost = float(raw.cost_sheet["night_store_cost_per_store_per_night_inr"])

    delivered["packaging_cost"] = pkg_cost
    # Primary official formula from cost_sheet.json:
    # Net revenue = 22% of (GMV - discount) + delivery fee
    delivered["net_revenue"] = (
        gm_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    )
    # Sensitivity formula (also deducting refunded GMV before gross margin)
    delivered["net_revenue_after_refunds"] = (
        gm_rate * (delivered["net_gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    )
    delivered["variable_cm"] = (
        delivered["net_revenue"] - delivered["rider_cost_per_order"] - delivered["packaging_cost"]
    )
    delivered["variable_cm_after_refunds"] = (
        delivered["net_revenue_after_refunds"]
        - delivered["rider_cost_per_order"]
        - delivered["packaging_cost"]
    )

    # 8. Store-night fixed cost spine (includes zero-order store-nights)
    delivered_sl = delivered.loc[delivered["since_launch"]].copy()
    store_nights = build_store_night_spine(stores_clean, delivered_sl, store_night_cost)

    # Allocate store-night fixed cost to each night order (only for night orders since launch)
    sn_alloc = store_nights[["store_id", "date_ist", "allocated_cost_per_order"]].rename(
        columns={"allocated_cost_per_order": "night_store_cost_alloc"}
    )
    delivered = delivered.merge(sn_alloc, on=["store_id", "date_ist"], how="left")
    delivered["night_store_cost_alloc"] = np.where(
        delivered["is_night"] & delivered["since_launch"],
        delivered["night_store_cost_alloc"].fillna(0.0),
        0.0,
    )
    delivered["contribution_margin"] = (
        delivered["variable_cm"] - delivered["night_store_cost_alloc"]
    )
    delivered["contribution_margin_after_refunds"] = (
        delivered["variable_cm_after_refunds"] - delivered["night_store_cost_alloc"]
    )

    # 9. Experiment user-level table (ALL assigned users in denominator, including 0 orders)
    user_night_agg = (
        delivered_sl.loc[delivered_sl["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_refunds=("refund_amt", "sum"),
            night_discount=("discount", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_net_revenue=("net_revenue", "sum"),
            night_variable_cm=("variable_cm", "sum"),
        )
    )
    user_day_agg = (
        delivered_sl.loc[~delivered_sl["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_variable_cm=("variable_cm", "sum"),
        )
    )
    customers_clean = raw.customers.copy()
    customers_clean["city_clean"] = normalize_city_names(customers_clean["city"])

    experiment_users = (
        exp_raw.merge(
            customers_clean[["customer_id", "city_clean", "signup_date"]],
            on="customer_id",
            how="left",
        )
        .merge(user_night_agg, on="customer_id", how="left")
        .merge(user_day_agg, on="customer_id", how="left")
    )
    for col in [
        "night_orders", "day_orders",
    ]:
        experiment_users[col] = experiment_users[col].fillna(0).astype(int)
    for col in [
        "night_gmv", "night_refunds", "night_discount", "night_delivery_fee",
        "night_net_revenue", "night_variable_cm", "day_gmv", "day_variable_cm",
    ]:
        experiment_users[col] = experiment_users[col].fillna(0.0).astype(float)
    experiment_users["has_night_order"] = experiment_users["night_orders"] >= 1
    experiment_users["is_night_repeat"] = experiment_users["night_orders"] >= 2

    # 10. Financial consistency checks
    total_store_cost_spine = float(store_nights["store_cost_inr"].sum())
    total_store_cost_orders = float(delivered.loc[delivered["since_launch"], "night_store_cost_alloc"].sum())
    non_night_store_orders = int(
        delivered.loc[delivered["is_night"] & delivered["since_launch"] & (~delivered["night_enabled"])].shape[0]
    )

    dq_summary: dict[str, Any] = {
        "pipeline_run_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "raw_row_count": raw_row_count,
        "utc_raw_row_count": utc_raw_row_count,
        "ist_raw_row_count": ist_raw_row_count,
        "exact_full_duplicates": exact_full_duplicates,
        "duplicate_rows_removed": duplicate_rows_removed,
        "duplicate_rows_among_non_test": dup_rows_among_non_test,
        "cross_source_duplicate_orders": cross_source_duplicates,
        "test_rows_in_raw": test_rows_in_raw,
        "test_rows_removed_after_dedup": test_rows_removed_after_dedup,
        "city_spelling_fixes": city_spelling_fixes,
        "raw_city_counts": raw_city_counts,
        "clean_rows_all_statuses": int(len(orders_clean)),
        "clean_status_counts": clean_status_counts,
        "delivered_orders_all_16w": int(len(delivered)),
        "delivered_orders_since_launch": int(len(delivered_sl)),
        "delivered_night_since_launch": int(delivered_sl["is_night"].sum()),
        "delivered_day_since_launch": int((~delivered_sl["is_night"]).sum()),
        "unmatched_refunds": unmatched_refunds,
        "refund_count_all_16w": int(len(refunds)),
        "refund_cross_period_count": refund_cross_period,
        "refund_cross_launch_count": refund_cross_launch,
        "missing_rider_costs": missing_rider_costs,
        "night_enabled_stores": int(stores_clean["night_enabled"].sum()),
        "launch_nights_count": int(store_nights["date_ist"].nunique()),
        "total_store_nights": int(len(store_nights)),
        "zero_order_store_nights": int(store_nights["is_zero_order"].sum()),
        "non_night_enabled_night_orders": non_night_store_orders,
        "total_store_cost_spine_inr": round(total_store_cost_spine, 2),
        "total_store_cost_allocated_inr": round(total_store_cost_orders, 2),
        "min_timestamp_ist": str(delivered["created_at_ist"].min()),
        "max_timestamp_ist": str(delivered["created_at_ist"].max()),
        "cost_sheet": raw.cost_sheet,
        "raw_schemas": inspect_raw_schemas(raw),
        "date_range_check": {
            "total_days": int(delivered["date_ist"].nunique()),
            "since_launch_days": int(delivered_sl["date_ist"].nunique()),
            "night_orders_before_launch": int((delivered["is_night"] & ~delivered["since_launch"]).sum()),
        },
        "experiment_summary_counts": {
            "assigned_users_total": int(len(experiment_users)),
            "groups": {str(k): int(v) for k, v in experiment_users["experiment_group"].value_counts().items()},
        },
    }

    # Drop tz-aware helper column before parquet/duckdb export (keep clean created_at_ist)
    orders_clean_export = orders_clean.drop(columns=["ts_ist"]).copy()
    delivered_export = delivered.drop(columns=["ts_ist"]).copy()
    refunds_export = refunds.drop(columns=["ts_ist"]).copy()
    cancelled_export = cancelled.drop(columns=["ts_ist"]).copy()

    return CleanResult(
        orders_clean=orders_clean_export,
        delivered_orders=delivered_export,
        refunds=refunds_export,
        cancelled_orders=cancelled_export,
        store_nights=store_nights,
        experiment_users=experiment_users,
        stores=stores_clean,
        customers=customers_clean,
        riders=raw.riders.copy(),
        rider_cost_by_hour=rider_cost_df,
        cost_sheet=raw.cost_sheet,
        dq_summary=dq_summary,
    )


def persist_clean_outputs(result: CleanResult, processed_dir: Path | None = None, db_path: Path | None = None) -> None:
    """Write processed Parquet tables, JSON summaries, and DuckDB database."""
    out_dir = processed_dir or config.PROCESSED_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    target_db = db_path or config.DB_PATH
    target_db.parent.mkdir(parents=True, exist_ok=True)

    # Parquet files
    result.orders_clean.to_parquet(out_dir / "orders_clean.parquet", index=False)
    result.delivered_orders.to_parquet(out_dir / "delivered_orders.parquet", index=False)
    result.refunds.to_parquet(out_dir / "refunds.parquet", index=False)
    result.cancelled_orders.to_parquet(out_dir / "cancelled_orders.parquet", index=False)
    result.store_nights.to_parquet(out_dir / "store_nights.parquet", index=False)
    result.experiment_users.to_parquet(out_dir / "experiment_users.parquet", index=False)
    result.stores.to_parquet(out_dir / "stores.parquet", index=False)
    result.customers.to_parquet(out_dir / "customers.parquet", index=False)
    result.riders.to_parquet(out_dir / "riders.parquet", index=False)
    result.rider_cost_by_hour.to_parquet(out_dir / "rider_cost_by_hour.parquet", index=False)

    with open(out_dir / "data_quality_summary.json", "w", encoding="utf-8") as f:
        json.dump(result.dq_summary, f, indent=2, default=str)

    # Build DuckDB database atomically
    if target_db.exists():
        target_db.unlink()
    con = duckdb.connect(str(target_db))
    try:
        con.register("df_delivered", result.delivered_orders)
        con.register("df_refunds", result.refunds)
        con.register("df_cancelled", result.cancelled_orders)
        con.register("df_store_nights", result.store_nights)
        con.register("df_experiment", result.experiment_users)
        con.register("df_stores", result.stores)
        con.register("df_customers", result.customers)
        con.register("df_riders", result.riders)
        con.register("df_rider_costs", result.rider_cost_by_hour)

        con.execute("CREATE TABLE delivered_orders AS SELECT * FROM df_delivered")
        con.execute("CREATE TABLE refunds AS SELECT * FROM df_refunds")
        con.execute("CREATE TABLE cancelled_orders AS SELECT * FROM df_cancelled")
        con.execute("CREATE TABLE store_nights AS SELECT * FROM df_store_nights")
        con.execute("CREATE TABLE experiment_users AS SELECT * FROM df_experiment")
        con.execute("CREATE TABLE stores AS SELECT * FROM df_stores")
        con.execute("CREATE TABLE customers AS SELECT * FROM df_customers")
        con.execute("CREATE TABLE riders AS SELECT * FROM df_riders")
        con.execute("CREATE TABLE rider_cost_by_hour AS SELECT * FROM df_rider_costs")

        # Convenience views for SQL clarity
        con.execute("""
            CREATE VIEW orders_since_launch AS
            SELECT * FROM delivered_orders WHERE since_launch = TRUE
        """)
        con.execute("""
            CREATE VIEW night_orders_since_launch AS
            SELECT * FROM delivered_orders WHERE since_launch = TRUE AND is_night = TRUE
        """)
        con.execute("""
            CREATE VIEW day_orders_since_launch AS
            SELECT * FROM delivered_orders WHERE since_launch = TRUE AND is_night = FALSE
        """)
    finally:
        con.close()


def build_duckdb_from_parquet(
    processed_dir: Path | None = None,
    db_path: Path | None = None,
) -> Path:
    """Rebuild DuckDB database and views directly from processed Parquet files (for fresh cloud deploys)."""
    src_dir = processed_dir or config.PROCESSED_DIR
    target_db = db_path or config.DB_PATH
    target_db.parent.mkdir(parents=True, exist_ok=True)
    if target_db.exists():
        target_db.unlink()

    table_files = {
        "delivered_orders": "delivered_orders.parquet",
        "refunds": "refunds.parquet",
        "cancelled_orders": "cancelled_orders.parquet",
        "store_nights": "store_nights.parquet",
        "experiment_users": "experiment_users.parquet",
        "stores": "stores.parquet",
        "customers": "customers.parquet",
        "riders": "riders.parquet",
        "rider_cost_by_hour": "rider_cost_by_hour.parquet",
    }
    con = duckdb.connect(str(target_db))
    try:
        for table_name, filename in table_files.items():
            pq_path = (src_dir / filename).resolve().as_posix()
            con.execute(f"CREATE TABLE {table_name} AS SELECT * FROM read_parquet('{pq_path}')")

        con.execute("""
            CREATE VIEW orders_since_launch AS
            SELECT * FROM delivered_orders WHERE since_launch = TRUE
        """)
        con.execute("""
            CREATE VIEW night_orders_since_launch AS
            SELECT * FROM delivered_orders WHERE since_launch = TRUE AND is_night = TRUE
        """)
        con.execute("""
            CREATE VIEW day_orders_since_launch AS
            SELECT * FROM delivered_orders WHERE since_launch = TRUE AND is_night = FALSE
        """)
    finally:
        con.close()
    return target_db


def run_pipeline(raw_dir: Path | None = None, processed_dir: Path | None = None, db_path: Path | None = None) -> CleanResult:
    """Run the end-to-end ingestion, cleaning, and DuckDB build pipeline."""
    raw = load_raw_dataset(raw_dir)
    result = clean_dataset(raw)
    persist_clean_outputs(result, processed_dir, db_path)
    return result


if __name__ == "__main__":
    res = run_pipeline()
    print("Pipeline complete!")
    print(f"  Raw rows: {res.dq_summary['raw_row_count']:,}")
    print(f"  UTC raw rows: {res.dq_summary['utc_raw_row_count']:,}")
    print(f"  Duplicate rows removed: {res.dq_summary['duplicate_rows_removed']:,}")
    print(f"  Test rows removed (after dedup): {res.dq_summary['test_rows_removed_after_dedup']:,}")
    print(f"  Delivered orders (16w): {res.dq_summary['delivered_orders_all_16w']:,}")
    print(f"  Delivered orders (since launch): {res.dq_summary['delivered_orders_since_launch']:,}")
    print(f"  Total store-nights: {res.dq_summary['total_store_nights']:,} (zero-order: {res.dq_summary['zero_order_store_nights']})")
    print(f"  Database saved to: {config.DB_PATH}")
