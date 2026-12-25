"""Operational deep-dive analytics: rider utilization, promo codes, and MOV distribution."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.analytics.queries import get_connection


def get_rider_utilization(city: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    """Compute rider-level workload, delivery speed, and on-time % (night vs day since launch)."""
    city_sql = " AND city_clean = ?" if (city and city != "All") else ""
    params = [city] if (city and city != "All") else []

    with get_connection(db_path) as con:
        by_city = con.execute(
            f"""
            SELECT
                city_clean AS city,
                COUNT(DISTINCT rider_id) AS active_riders,
                COUNT(*) AS night_orders,
                ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT rider_id), 1) AS orders_per_rider,
                ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0.0 END), 2) AS on_time_pct,
                ROUND(SUM(rider_cost_per_order), 2) AS total_rider_cost
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            GROUP BY city_clean
            ORDER BY orders_per_rider DESC
            """,
            params,
        ).fetchdf()

        rider_dist = con.execute(
            f"""
            SELECT
                rider_id,
                city_clean AS city,
                COUNT(*) AS night_orders,
                ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0.0 END), 2) AS on_time_pct,
                SUM(CASE WHEN NOT on_time THEN 1 ELSE 0 END) AS late_orders
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            GROUP BY rider_id, city_clean
            ORDER BY night_orders DESC
            """,
            params,
        ).fetchdf()

        total_roster = int(
            con.execute(
                f"SELECT COUNT(*) FROM riders WHERE 1=1 {'AND city = ?' if (city and city != 'All') else ''}",
                params,
            ).fetchone()[0]
        )

    return {
        "total_roster": total_roster,
        "by_city": by_city,
        "riders": rider_dist,
        "workload_ratio_max_min": round(
            float(by_city["orders_per_rider"].max() / by_city["orders_per_rider"].min()), 2
        ) if len(by_city) >= 2 and by_city["orders_per_rider"].min() > 0 else 1.0,
    }


def get_promo_performance(city: str | None = None, db_path: Path | None = None) -> pd.DataFrame:
    """Compare promo-code orders (NIGHT15, SAVE15) vs organic (No Promo) since launch."""
    city_sql = " AND city_clean = ?" if (city and city != "All") else ""
    params = [city] if (city and city != "All") else []

    with get_connection(db_path) as con:
        df = con.execute(
            f"""
            SELECT
                period,
                COALESCE(promo_code, 'No Promo') AS promo_code,
                COUNT(*) AS orders,
                ROUND(SUM(gmv), 2) AS gmv,
                ROUND(AVG(gmv), 2) AS aov,
                ROUND(SUM(discount), 2) AS total_discount,
                ROUND(AVG(discount), 2) AS avg_discount,
                ROUND(AVG(net_revenue), 2) AS avg_net_revenue,
                ROUND(AVG(variable_cm), 2) AS avg_variable_cm,
                ROUND(SUM(refund_amt) / NULLIF(SUM(gmv), 0) * 100.0, 2) AS refund_rate_pct
            FROM delivered_orders
            WHERE since_launch = TRUE {city_sql}
            GROUP BY period, COALESCE(promo_code, 'No Promo')
            ORDER BY period, orders DESC
            """,
            params,
        ).fetchdf()

    if not df.empty:
        totals = df.groupby("period")["orders"].transform("sum")
        df["order_share_pct"] = (df["orders"] / totals * 100.0).round(2)
    return df


def get_night_mov_curve(city: str | None = None, db_path: Path | None = None) -> pd.DataFrame:
    """Compute share of night orders qualifying for free delivery across MOV thresholds."""
    city_sql = " AND city_clean = ?" if (city and city != "All") else ""
    params = [city] if (city and city != "All") else []
    thresholds = [0, 200, 300, 400, 450, 500, 550, 600, 650, 700, 800, 1000]

    with get_connection(db_path) as con:
        gmv_series = con.execute(
            f"""
            SELECT gmv, delivery_fee
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            """,
            params,
        ).fetchdf()

    n = len(gmv_series)
    rows = []
    for t in thresholds:
        qual_mask = gmv_series["gmv"] >= t
        qual_pct = float(qual_mask.mean() * 100.0) if n else 0.0
        paying_pct = 100.0 - qual_pct
        # Expected realized fee if paying orders pay ₹25 and qualifying orders pay ₹0
        expected_fee_25 = paying_pct / 100.0 * 25.0
        rows.append({
            "mov_threshold_inr": t,
            "qualifying_orders_pct": round(qual_pct, 1),
            "fee_paying_orders_pct": round(paying_pct, 1),
            "avg_realized_fee_at_25": round(expected_fee_25, 2),
            "orders_above": int(qual_mask.sum()),
            "orders_below": int((~qual_mask).sum()),
        })
    return pd.DataFrame(rows)
