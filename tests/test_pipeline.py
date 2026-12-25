"""Data quality, refund reconciliation, and zero-order store-night tests."""

import pandas as pd

from src.analytics.queries import get_connection, load_dq_summary
from src.cleaning.pipeline import build_store_night_spine


def test_zero_order_store_nights_included():
    """Verify fixed ₹2,300 store-night cost applies even when a night-enabled store has 0 orders."""
    stores = pd.DataFrame({
        "store_id": ["S1", "S2", "S3"],
        "city": ["Bengaluru", "Bengaluru", "Mumbai"],
        "night_enabled": [True, True, False],
    })
    delivered_sl = pd.DataFrame({
        "order_id": ["O1", "O2"],
        "store_id": ["S1", "S1"],
        "date_ist": [pd.Timestamp("2026-09-28").date(), pd.Timestamp("2026-09-28").date()],
        "is_night": [True, True],
        "gmv": [500.0, 500.0],
        "refund_amt": [0.0, 0.0],
        "net_revenue": [125.0, 125.0],
        "rider_cost_per_order": [58.0, 58.0],
        "packaging_cost": [7.0, 7.0],
    })
    spine = build_store_night_spine(stores, delivered_sl, night_store_cost=2300.0)
    # 2 night-enabled stores x 1 date = 2 store-nights; S3 excluded; S2 has 0 orders
    assert len(spine) == 2
    assert spine["is_zero_order"].sum() == 1
    assert spine["store_cost_inr"].sum() == 4600.0
    s2 = spine.loc[spine["store_id"] == "S2"].iloc[0]
    assert s2["night_orders"] == 0
    assert s2["store_night_cm"] == -2300.0


def test_dq_summary_integrity():
    dq = load_dq_summary()
    assert dq["raw_row_count"] == 340249
    assert dq["utc_raw_row_count"] == 102224
    assert dq["duplicate_rows_removed"] == 3702
    assert dq["test_rows_removed_after_dedup"] == 900
    assert dq["unmatched_refunds"] == 0
    assert dq["missing_rider_costs"] == 0
    assert dq["non_night_enabled_night_orders"] == 0
    assert dq["delivered_orders_all_16w"] == 316981
    assert dq["total_store_nights"] == 16 * 56
    assert dq["total_store_cost_spine_inr"] == 16 * 56 * 2300.0


def test_no_duplicate_order_ids_or_test_orders_in_db():
    with get_connection() as con:
        dup_cnt = con.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM delivered_orders"
        ).fetchone()[0]
        test_cnt = con.execute(
            "SELECT COUNT(*) FROM delivered_orders WHERE is_test = TRUE"
        ).fetchone()[0]
        non_del = con.execute(
            "SELECT COUNT(*) FROM delivered_orders WHERE status != 'DELIVERED'"
        ).fetchone()[0]
        cities = sorted([r[0] for r in con.execute("SELECT DISTINCT city_clean FROM delivered_orders").fetchall()])

    assert dup_cnt == 0
    assert test_cnt == 0
    assert non_del == 0
    assert cities == ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]


def test_refund_reconciliation_and_no_double_counting():
    with get_connection() as con:
        ref_table_sum = float(con.execute("SELECT SUM(refund_amt) FROM refunds").fetchone()[0])
        deliv_ref_sum = float(con.execute("SELECT SUM(refund_amt) FROM delivered_orders").fetchone()[0])
        neg_gmv = con.execute("SELECT COUNT(*) FROM delivered_orders WHERE gmv <= 0").fetchone()[0]
        net_gmv_diff = float(con.execute(
            "SELECT ABS(SUM(gmv) - SUM(refund_amt) - SUM(net_gmv)) FROM delivered_orders"
        ).fetchone()[0])

    assert abs(ref_table_sum - deliv_ref_sum) < 1e-4
    assert neg_gmv == 0
    assert net_gmv_diff < 1e-4
