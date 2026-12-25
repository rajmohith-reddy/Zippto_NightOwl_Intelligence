"""Load and inspect raw source files without modifying them."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src import config


@dataclass(frozen=True)
class RawDataset:
    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_sheet: dict[str, Any]
    rider_cost_by_hour: pd.DataFrame


EXPECTED_SCHEMAS: dict[str, set[str]] = {
    "orders": {
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promo_code", "promised_minutes",
        "delivered_minutes", "is_test",
    },
    "customers": {"customer_id", "city", "signup_date"},
    "stores": {"store_id", "city", "night_enabled"},
    "riders": {"rider_id", "city"},
    "experiment_assignment": {"customer_id", "experiment_group", "assigned_at"},
    "rider_cost_by_hour": {"hour", "rider_cost_per_order"},
}


def validate_schema(df: pd.DataFrame, table_name: str) -> None:
    """Verify all required columns exist in a raw dataframe."""
    expected = EXPECTED_SCHEMAS[table_name]
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"Table '{table_name}' missing required columns: {sorted(missing)}")


def load_raw_dataset(raw_dir: Path | None = None) -> RawDataset:
    """Read all raw CSV and JSON source files into memory."""
    base = raw_dir or config.RAW_DIR

    orders = pd.read_csv(base / "orders.csv", dtype={"promo_code": "object"})
    customers = pd.read_csv(base / "customers.csv")
    stores = pd.read_csv(base / "stores.csv")
    riders = pd.read_csv(base / "riders.csv")
    experiment_assignment = pd.read_csv(base / "experiment_assignment.csv")
    rider_cost_by_hour = pd.read_csv(base / "cost_rider_by_hour.csv")
    with open(base / "cost_sheet.json", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    validate_schema(orders, "orders")
    validate_schema(customers, "customers")
    validate_schema(stores, "stores")
    validate_schema(riders, "riders")
    validate_schema(experiment_assignment, "experiment_assignment")
    validate_schema(rider_cost_by_hour, "rider_cost_by_hour")

    required_cost_keys = {
        "gross_margin_on_goods",
        "packaging_cost_per_order",
        "night_store_cost_per_store_per_night_inr",
    }
    missing_keys = required_cost_keys - set(cost_sheet.keys())
    if missing_keys:
        raise ValueError(f"cost_sheet.json missing required keys: {sorted(missing_keys)}")

    # Ensure all 24 hours are present in rider_cost_by_hour
    hours_present = set(rider_cost_by_hour["hour"].astype(int).tolist())
    missing_hours = set(range(24)) - hours_present
    if missing_hours:
        raise ValueError(f"cost_rider_by_hour.csv missing hours: {sorted(missing_hours)}")

    return RawDataset(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_sheet=cost_sheet,
        rider_cost_by_hour=rider_cost_by_hour,
    )


def inspect_raw_schemas(raw: RawDataset) -> list[dict[str, Any]]:
    """Return compact schema metadata for raw tables."""
    tables = [
        ("orders.csv", raw.orders),
        ("customers.csv", raw.customers),
        ("stores.csv", raw.stores),
        ("riders.csv", raw.riders),
        ("experiment_assignment.csv", raw.experiment_assignment),
        ("cost_rider_by_hour.csv", raw.rider_cost_by_hour),
    ]
    report: list[dict[str, Any]] = []
    for name, df in tables:
        report.append({
            "file": name,
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": list(df.columns),
            "null_cells": int(df.isna().sum().sum()),
        })
    return report
