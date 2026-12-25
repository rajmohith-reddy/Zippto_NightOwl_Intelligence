"""Interactive Decision Lab: transparent night unit-economics scenario simulator."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.analytics.queries import get_city_performance, get_connection, get_store_night_performance, load_dq_summary


@dataclass(frozen=True)
class ScenarioInputs:
    """User-configurable levers for night delivery profitability simulation."""

    city_filter: str = "All"
    delivery_fee_inr: float | None = None        # Override avg delivery fee (INR/order); None = baseline
    discount_change_pct: float = 0.0             # % change in average discount (-100 to +100)
    rider_cost_change_pct: float = 0.0           # % change in night rider cost (-50 to +50)
    store_cost_change_pct: float = 0.0           # % change in night store fixed cost (-100 to +50)
    aov_uplift_pct: float = 0.0                  # % change in night AOV (e.g., MOV threshold or bundles)
    order_volume_change_pct: float = 0.0         # % change in night order volume (e.g., elasticity / demand growth)
    include_refund_drag: bool = False            # Sensitivity toggle: deduct refunded GMV before 22% margin


def simulate_night_scenario(
    inputs: ScenarioInputs,
    db_path: Path | None = None,
    processed_dir: Path | None = None,
) -> dict[str, Any]:
    """Compare baseline vs proposed night economics with transparent formulas."""
    dq = load_dq_summary(processed_dir)
    gm_rate = float(dq["cost_sheet"]["gross_margin_on_goods"])
    pkg_cost_per_order = float(dq["cost_sheet"]["packaging_cost_per_order"])

    city_df = get_city_performance(period="Night", since_launch_only=True, db_path=db_path)
    if inputs.city_filter != "All":
        city_df = city_df.loc[city_df["city"] == inputs.city_filter].copy()

    rows: list[dict[str, Any]] = []
    for _, r in city_df.iterrows():
        base_orders = float(r["orders"])
        base_gmv_per_order = float(r["aov"])
        base_refund_rate = float(r["refund_rate_pct"]) / 100.0
        base_disc_per_order = float(r["avg_discount"])
        base_dfee_per_order = float(r["avg_delivery_fee"])
        base_rider_per_order = float(r["avg_rider_cost"])
        base_store_cost = float(r["night_store_cost"])

        # Baseline calculation
        if inputs.include_refund_drag:
            base_goods_base = base_gmv_per_order * (1.0 - base_refund_rate) - base_disc_per_order
        else:
            base_goods_base = base_gmv_per_order - base_disc_per_order
        base_net_rev_po = gm_rate * base_goods_base + base_dfee_per_order
        base_var_cm_po = base_net_rev_po - base_rider_per_order - pkg_cost_per_order
        base_cm_total = base_orders * base_var_cm_po - base_store_cost
        base_cm_po = base_cm_total / base_orders if base_orders > 0 else 0.0

        # Proposed calculation
        new_orders = max(0.0, base_orders * (1.0 + inputs.order_volume_change_pct / 100.0))
        new_gmv_po = max(0.0, base_gmv_per_order * (1.0 + inputs.aov_uplift_pct / 100.0))
        new_disc_po = max(0.0, base_disc_per_order * (1.0 + inputs.discount_change_pct / 100.0))
        new_dfee_po = (
            max(0.0, float(inputs.delivery_fee_inr))
            if inputs.delivery_fee_inr is not None
            else base_dfee_per_order
        )
        new_rider_po = max(0.0, base_rider_per_order * (1.0 + inputs.rider_cost_change_pct / 100.0))
        new_store_cost = max(0.0, base_store_cost * (1.0 + inputs.store_cost_change_pct / 100.0))

        if inputs.include_refund_drag:
            new_goods_base = new_gmv_po * (1.0 - base_refund_rate) - new_disc_po
        else:
            new_goods_base = new_gmv_po - new_disc_po
        new_net_rev_po = gm_rate * new_goods_base + new_dfee_po
        new_var_cm_po = new_net_rev_po - new_rider_po - pkg_cost_per_order
        new_cm_total = new_orders * new_var_cm_po - new_store_cost
        new_cm_po = new_cm_total / new_orders if new_orders > 0 else 0.0

        # Breakeven orders per store-night at proposed variable CM
        store_nights = float(r["store_nights"])
        cost_per_store_night = new_store_cost / store_nights if store_nights > 0 else 0.0
        breakeven_orders_sn = (
            cost_per_store_night / new_var_cm_po if new_var_cm_po > 0 else float("inf")
        )
        current_orders_sn = new_orders / store_nights if store_nights > 0 else 0.0

        rows.append({
            "city": r["city"],
            "base_orders": int(round(base_orders)),
            "proposed_orders": int(round(new_orders)),
            "base_net_rev_po": round(base_net_rev_po, 2),
            "proposed_net_rev_po": round(new_net_rev_po, 2),
            "base_var_cm_po": round(base_var_cm_po, 2),
            "proposed_var_cm_po": round(new_var_cm_po, 2),
            "base_store_cost": round(base_store_cost, 2),
            "proposed_store_cost": round(new_store_cost, 2),
            "base_cm_total": round(base_cm_total, 2),
            "proposed_cm_total": round(new_cm_total, 2),
            "cm_total_delta": round(new_cm_total - base_cm_total, 2),
            "base_cm_po": round(base_cm_po, 2),
            "proposed_cm_po": round(new_cm_po, 2),
            "cm_po_delta": round(new_cm_po - base_cm_po, 2),
            "current_orders_per_store_night": round(current_orders_sn, 1),
            "breakeven_orders_per_store_night": round(breakeven_orders_sn, 1)
            if breakeven_orders_sn != float("inf") else None,
            "profitable": bool(new_cm_total >= 0),
        })

    by_city = pd.DataFrame(rows)

    tot_base_orders = float(by_city["base_orders"].sum())
    tot_new_orders = float(by_city["proposed_orders"].sum())
    tot_base_cm = float(by_city["base_cm_total"].sum())
    tot_new_cm = float(by_city["proposed_cm_total"].sum())
    tot_base_store = float(by_city["base_store_cost"].sum())
    tot_new_store = float(by_city["proposed_store_cost"].sum())

    base_cm_po = tot_base_cm / tot_base_orders if tot_base_orders > 0 else 0.0
    new_cm_po = tot_new_cm / tot_new_orders if tot_new_orders > 0 else 0.0

    # Average variable CM weighted across cities for breakeven
    w_var_cm = (
        float((by_city["proposed_orders"] * by_city["proposed_var_cm_po"]).sum()) / tot_new_orders
        if tot_new_orders > 0 else 0.0
    )
    total_sn = float(city_df["store_nights"].sum())
    avg_sn_cost = tot_new_store / total_sn if total_sn > 0 else 0.0
    overall_breakeven_sn = avg_sn_cost / w_var_cm if w_var_cm > 0 else None

    return {
        "inputs": {
            "city_filter": inputs.city_filter,
            "delivery_fee_inr": inputs.delivery_fee_inr,
            "discount_change_pct": inputs.discount_change_pct,
            "rider_cost_change_pct": inputs.rider_cost_change_pct,
            "store_cost_change_pct": inputs.store_cost_change_pct,
            "aov_uplift_pct": inputs.aov_uplift_pct,
            "order_volume_change_pct": inputs.order_volume_change_pct,
            "include_refund_drag": inputs.include_refund_drag,
        },
        "baseline": {
            "orders": int(tot_base_orders),
            "store_cost": round(tot_base_store, 2),
            "cm_total": round(tot_base_cm, 2),
            "cm_per_order": round(base_cm_po, 2),
        },
        "proposed": {
            "orders": int(tot_new_orders),
            "store_cost": round(tot_new_store, 2),
            "cm_total": round(tot_new_cm, 2),
            "cm_per_order": round(new_cm_po, 2),
            "weighted_var_cm_per_order": round(w_var_cm, 2),
            "breakeven_orders_per_store_night": round(overall_breakeven_sn, 1)
            if overall_breakeven_sn is not None else None,
            "current_orders_per_store_night": round(tot_new_orders / total_sn, 1) if total_sn else 0.0,
        },
        "delta": {
            "orders": int(tot_new_orders - tot_base_orders),
            "cm_total": round(tot_new_cm - tot_base_cm, 2),
            "cm_per_order": round(new_cm_po - base_cm_po, 2),
        },
        "by_city": by_city,
        "assumptions": [
            f"Gross margin on goods held constant at {gm_rate*100:.0f}% (from cost_sheet.json).",
            f"Packaging cost held constant at ₹{pkg_cost_per_order:.0f}/order (from cost_sheet.json).",
            "Fixed night store cost scales with store_cost_change_pct and is allocated across ALL store-nights (including zero-order store-nights).",
            "Volume change is an explicit user input (no hidden price-elasticity assumption) so management can stress-test elasticity directly.",
            "Refund drag toggle lets you compare official cost_sheet.json formula (gross GMV) against refund-adjusted net GMV.",
        ],
    }


def simulate_mov_threshold(
    mov_threshold_inr: float = 599.0,
    fee_below_mov: float = 25.0,
    retention_of_below_mov_pct: float = 95.0,
    city_filter: str = "All",
    db_path: Path | None = None,
    processed_dir: Path | None = None,
) -> dict[str, Any]:
    """Simulate tiered Minimum-Order-Value (MOV) free delivery using actual order GMV distribution."""
    dq = load_dq_summary(processed_dir)
    gm_rate = float(dq["cost_sheet"]["gross_margin_on_goods"])
    pkg_cost = float(dq["cost_sheet"]["packaging_cost_per_order"])
    city_sql = " AND city_clean = ?" if city_filter != "All" else ""
    params = [city_filter] if city_filter != "All" else []

    with get_connection(db_path) as con:
        orders = con.execute(
            f"""
            SELECT gmv, discount, delivery_fee, rider_cost_per_order, variable_cm
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            """,
            params,
        ).fetchdf()
        store_cost = float(
            con.execute(
                f"SELECT COALESCE(SUM(store_cost_inr), 0.0) FROM store_nights WHERE 1=1 {city_sql}",
                params,
            ).fetchone()[0]
        )

    qualifies = orders["gmv"] >= mov_threshold_inr
    base_cm = float(orders["variable_cm"].sum()) - store_cost
    base_orders = len(orders)

    # Qualifying orders pay ₹0 fee (100% retained); below-MOV pay fee_below_mov (retained at retention_of_below_mov_pct)
    q_df = orders.loc[qualifies]
    b_df = orders.loc[~qualifies]
    q_var_cm = float((gm_rate * (q_df["gmv"] - q_df["discount"]) + 0.0 - q_df["rider_cost_per_order"] - pkg_cost).sum())
    b_var_cm_full = float((gm_rate * (b_df["gmv"] - b_df["discount"]) + fee_below_mov - b_df["rider_cost_per_order"] - pkg_cost).sum())
    ret_factor = max(0.0, min(1.0, retention_of_below_mov_pct / 100.0))

    new_orders = int(round(len(q_df) + len(b_df) * ret_factor))
    new_cm = q_var_cm + b_var_cm_full * ret_factor - store_cost
    avg_realized_fee = float((len(b_df) * ret_factor * fee_below_mov) / new_orders) if new_orders else 0.0

    return {
        "mov_threshold_inr": mov_threshold_inr,
        "fee_below_mov": fee_below_mov,
        "retention_of_below_mov_pct": retention_of_below_mov_pct,
        "qualifying_share_pct": round(float(qualifies.mean() * 100.0), 1) if base_orders else 0.0,
        "avg_realized_fee": round(avg_realized_fee, 2),
        "base_orders": base_orders,
        "proposed_orders": new_orders,
        "base_cm_total": round(base_cm, 2),
        "proposed_cm_total": round(new_cm, 2),
        "cm_delta": round(new_cm - base_cm, 2),
        "proposed_cm_per_order": round(new_cm / new_orders, 2) if new_orders else 0.0,
    }


def simulate_store_closures(
    closed_store_ids: list[str],
    demand_recapture_pct: float = 35.0,
    city_filter: str = "All",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Simulate closing specific night-enabled stores with optional nearby-store demand recapture."""
    stores_df = get_store_night_performance(city=city_filter, db_path=db_path)
    closed_set = set(closed_store_ids)
    closed_df = stores_df.loc[stores_df["store_id"].isin(closed_set)]
    open_df = stores_df.loc[~stores_df["store_id"].isin(closed_set)]

    base_cm = float(stores_df["cm_total"].sum())
    base_orders = int(stores_df["orders"].sum())
    saved_store_cost = float(closed_df["store_cost"].sum())

    # Variable CM on closed-store orders
    closed_var_cm = float(
        (closed_df["net_revenue"] - closed_df["rider_cost"] - closed_df["packaging_cost"]).sum()
    )
    recap = max(0.0, min(1.0, demand_recapture_pct / 100.0))
    # Only un-recaptured variable CM is lost; fixed cost of closed stores is 100% saved!
    new_cm = float(open_df["cm_total"].sum()) + closed_var_cm * recap
    new_orders = int(round(float(open_df["orders"].sum()) + float(closed_df["orders"].sum()) * recap))

    return {
        "closed_stores": sorted(list(closed_set & set(stores_df["store_id"].tolist()))),
        "closed_count": int(len(closed_df)),
        "open_count": int(len(open_df)),
        "saved_store_cost": round(saved_store_cost, 2),
        "base_orders": base_orders,
        "proposed_orders": new_orders,
        "orders_lost": int(base_orders - new_orders),
        "base_cm_total": round(base_cm, 2),
        "proposed_cm_total": round(new_cm, 2),
        "cm_delta": round(new_cm - base_cm, 2),
        "base_cm_per_order": round(base_cm / base_orders, 2) if base_orders else 0.0,
        "proposed_cm_per_order": round(new_cm / new_orders, 2) if new_orders else 0.0,
    }
