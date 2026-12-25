"""Customer intelligence, segmentation, and repeat behavior analytics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.analytics.queries import get_connection


def get_customer_intelligence(city: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    """Compute night customer repeat rate, frequency segments, city breakdown, and trends."""
    city_sql = " AND city_clean = ?" if (city and city != "All") else ""
    params = [city] if (city and city != "All") else []

    with get_connection(db_path) as con:
        cust_night = con.execute(
            f"""
            SELECT
                customer_id,
                city_clean AS city,
                experiment_group,
                COUNT(*) AS night_orders,
                SUM(gmv) AS total_gmv,
                SUM(refund_amt) AS total_refunds,
                AVG(gmv) AS aov,
                SUM(variable_cm) AS total_variable_cm,
                MIN(date_ist) AS first_night_date,
                MAX(date_ist) AS last_night_date,
                COUNT(DISTINCT date_ist) AS active_nights
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            GROUP BY customer_id, city_clean, experiment_group
            """,
            params,
        ).fetchdf()

        total_assigned = int(
            con.execute(
                f"SELECT COUNT(*) FROM experiment_users WHERE 1=1 {city_sql}",
                params,
            ).fetchone()[0]
        )

        # Day+Night customer overlap
        overlap = con.execute(
            f"""
            WITH c_flags AS (
                SELECT
                    customer_id,
                    MAX(CASE WHEN is_night THEN 1 ELSE 0 END) AS has_night,
                    MAX(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS has_day
                FROM delivered_orders
                WHERE since_launch = TRUE {city_sql}
                GROUP BY customer_id
            )
            SELECT
                CASE
                    WHEN has_night = 1 AND has_day = 1 THEN 'Both Day & Night'
                    WHEN has_night = 1 THEN 'Night Only'
                    ELSE 'Day Only'
                END AS customer_type,
                COUNT(*) AS customers
            FROM c_flags
            GROUP BY 1
            ORDER BY customers DESC
            """,
            params,
        ).fetchdf()

        # Weekly new vs repeat night customers
        weekly_cust = con.execute(
            f"""
            WITH first_night AS (
                SELECT customer_id, MIN(week_num) AS first_week
                FROM delivered_orders
                WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
                GROUP BY customer_id
            ),
            wk AS (
                SELECT DISTINCT week_num, customer_id
                FROM delivered_orders
                WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            )
            SELECT
                w.week_num,
                SUM(CASE WHEN w.week_num = f.first_week THEN 1 ELSE 0 END) AS new_night_customers,
                SUM(CASE WHEN w.week_num > f.first_week THEN 1 ELSE 0 END) AS returning_night_customers,
                COUNT(*) AS active_night_customers
            FROM wk w
            JOIN first_night f USING (customer_id)
            GROUP BY w.week_num
            ORDER BY w.week_num
            """,
            params + params,
        ).fetchdf()

        # Repeat rate by city (ignoring single city filter so chart can compare all when All)
        city_repeat = con.execute(
            """
            WITH c AS (
                SELECT city_clean AS city, customer_id, COUNT(*) AS n_orders, AVG(gmv) AS aov
                FROM delivered_orders
                WHERE since_launch = TRUE AND is_night = TRUE
                GROUP BY city_clean, customer_id
            )
            SELECT
                city,
                COUNT(*) AS night_customers,
                SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
                ROUND(100.0 * SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct,
                ROUND(AVG(n_orders), 2) AS avg_night_orders,
                ROUND(AVG(aov), 2) AS avg_cust_aov
            FROM c
            GROUP BY city
            ORDER BY repeat_rate_pct DESC
            """
        ).fetchdf()

        # Acquisition cohort retention matrix (W9–W16)
        cohort_raw = con.execute(
            f"""
            WITH first_wk AS (
                SELECT customer_id, MIN(week_num) AS cohort_week
                FROM delivered_orders
                WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
                GROUP BY customer_id
            ),
            active AS (
                SELECT DISTINCT customer_id, week_num
                FROM delivered_orders
                WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            )
            SELECT
                f.cohort_week,
                (a.week_num - f.cohort_week) AS week_offset,
                COUNT(DISTINCT a.customer_id) AS active_users
            FROM first_wk f
            JOIN active a USING (customer_id)
            GROUP BY f.cohort_week, week_offset
            ORDER BY f.cohort_week, week_offset
            """,
            params + params,
        ).fetchdf()

    if not cohort_raw.empty:
        cohort_sizes = cohort_raw.loc[cohort_raw["week_offset"] == 0, ["cohort_week", "active_users"]].rename(
            columns={"active_users": "cohort_size"}
        )
        cohort_raw = cohort_raw.merge(cohort_sizes, on="cohort_week", how="left")
        cohort_raw["retention_pct"] = (cohort_raw["active_users"] / cohort_raw["cohort_size"] * 100.0).round(1)
        cohort_matrix = cohort_raw.pivot(index="cohort_week", columns="week_offset", values="retention_pct")
        cohort_matrix.index = [f"W{int(w)} (n={int(cohort_sizes.loc[cohort_sizes['cohort_week']==w, 'cohort_size'].iloc[0]):,})" for w in cohort_matrix.index]
        cohort_matrix.columns = [f"+{int(c)}w" for c in cohort_matrix.columns]
    else:
        cohort_matrix = pd.DataFrame()

    # Segment assignment
    def _segment(n: int) -> str:
        if n == 1:
            return "1x Trial"
        if n <= 3:
            return "2–3x Occasional"
        if n <= 7:
            return "4–7x Regular"
        return "8+ Power Owl"

    cust_night["segment"] = cust_night["night_orders"].apply(_segment)
    seg_order = ["1x Trial", "2–3x Occasional", "4–7x Regular", "8+ Power Owl"]
    segments = (
        cust_night.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            orders=("night_orders", "sum"),
            gmv=("total_gmv", "sum"),
            refunds=("total_refunds", "sum"),
            variable_cm=("total_variable_cm", "sum"),
            avg_orders=("night_orders", "mean"),
            avg_aov=("aov", "mean"),
        )
    )
    segments["segment"] = pd.Categorical(segments["segment"], categories=seg_order, ordered=True)
    segments = segments.sort_values("segment").reset_index(drop=True)
    segments["customer_share_pct"] = (segments["customers"] / len(cust_night) * 100.0).round(2)
    segments["order_share_pct"] = (segments["orders"] / segments["orders"].sum() * 100.0).round(2)
    segments["gmv_share_pct"] = (segments["gmv"] / segments["gmv"].sum() * 100.0).round(2)

    # Frequency histogram (1..12+)
    freq = cust_night["night_orders"].clip(upper=12).value_counts().sort_index().reset_index()
    freq.columns = ["order_count_bucket", "customers"]
    freq["bucket_label"] = freq["order_count_bucket"].apply(lambda x: "12+" if x == 12 else str(int(x)))

    n_total_night = int(len(cust_night))
    n_repeat = int((cust_night["night_orders"] >= 2).sum())
    repeat_rate_pct = (n_repeat / n_total_night * 100.0) if n_total_night else 0.0

    # Repeat rate by experiment group
    exp_repeat = (
        cust_night.groupby("experiment_group", as_index=False)
        .agg(
            night_customers=("customer_id", "count"),
            repeat_customers=("night_orders", lambda s: int((s >= 2).sum())),
            avg_orders=("night_orders", "mean"),
            avg_gmv=("total_gmv", "mean"),
        )
    )
    exp_repeat["repeat_rate_pct"] = (
        exp_repeat["repeat_customers"] / exp_repeat["night_customers"] * 100.0
    ).round(2)

    return {
        "total_assigned_users": total_assigned,
        "total_night_customers": n_total_night,
        "repeat_night_customers": n_repeat,
        "night_repeat_rate_pct": round(repeat_rate_pct, 2),
        "night_penetration_pct": round(n_total_night / total_assigned * 100.0, 2) if total_assigned else 0.0,
        "avg_night_orders_per_customer": round(float(cust_night["night_orders"].mean()), 2) if n_total_night else 0.0,
        "avg_customer_aov": round(float(cust_night["aov"].mean()), 2) if n_total_night else 0.0,
        "avg_customer_gmv": round(float(cust_night["total_gmv"].mean()), 2) if n_total_night else 0.0,
        "segments": segments,
        "frequency_distribution": freq,
        "city_repeat": city_repeat,
        "experiment_repeat": exp_repeat,
        "day_night_overlap": overlap,
        "weekly_customers": weekly_cust,
        "cohort_matrix": cohort_matrix,
    }
