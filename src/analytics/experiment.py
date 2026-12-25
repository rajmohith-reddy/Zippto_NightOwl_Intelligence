"""Free-delivery A/B experiment statistical and unit-economics analysis."""

from __future__ import annotations

from math import erf, erfc, sqrt
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.analytics.queries import get_connection


def _normal_two_sided_p(z_abs: float) -> float:
    return float(erfc(abs(z_abs) / sqrt(2.0)))


def _welch_ttest(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Two-sided Welch's t-test with normal approximation (valid for N > 20,000)."""
    mean_a, mean_b = float(a.mean()), float(b.mean())
    var_a, var_b = float(a.var(ddof=1)), float(b.var(ddof=1))
    n_a, n_b = len(a), len(b)
    diff = mean_a - mean_b
    se = sqrt(var_a / n_a + var_b / n_b)
    t_stat = diff / se if se > 0 else 0.0
    p_val = _normal_two_sided_p(abs(t_stat))
    ci_low = diff - 1.96 * se
    ci_high = diff + 1.96 * se
    lift_pct = (diff / mean_b * 100.0) if mean_b != 0 else 0.0
    return {
        "mean_treatment": mean_a,
        "mean_control": mean_b,
        "std_treatment": sqrt(var_a),
        "std_control": sqrt(var_b),
        "abs_diff": diff,
        "se": se,
        "t_stat": t_stat,
        "p_value": p_val,
        "ci_95_low": ci_low,
        "ci_95_high": ci_high,
        "lift_pct": lift_pct,
        "ci_95_lift_low_pct": (ci_low / mean_b * 100.0) if mean_b != 0 else 0.0,
        "ci_95_lift_high_pct": (ci_high / mean_b * 100.0) if mean_b != 0 else 0.0,
    }


def _bootstrap_ci_diff(
    a: np.ndarray,
    b: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
) -> dict[str, float]:
    """Non-parametric bootstrap 95% CI on mean(a) - mean(b) for zero-inflated order counts."""
    rng = np.random.default_rng(seed)
    n_a, n_b = len(a), len(b)
    if n_a == 0 or n_b == 0:
        return {"boot_ci_low": 0.0, "boot_ci_high": 0.0, "boot_lift_low_pct": 0.0, "boot_lift_high_pct": 0.0}
    # Chunked vectorized resampling for low memory & speed
    diffs = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        m_a = a[rng.integers(0, n_a, size=n_a)].mean()
        m_b = b[rng.integers(0, n_b, size=n_b)].mean()
        diffs[i] = m_a - m_b
    low, high = np.percentile(diffs, [2.5, 97.5])
    base = float(b.mean())
    return {
        "boot_ci_low": round(float(low), 5),
        "boot_ci_high": round(float(high), 5),
        "boot_lift_low_pct": round(float(low / base * 100.0), 2) if base else 0.0,
        "boot_lift_high_pct": round(float(high / base * 100.0), 2) if base else 0.0,
        "n_bootstrap": n_boot,
    }


def _srm_chi_square(n_treat: int, n_ctrl: int) -> dict[str, Any]:
    """Sample Ratio Mismatch (50/50 split) chi-square test with 1 df."""
    total = n_treat + n_ctrl
    expected = total / 2.0
    chi2 = ((n_treat - expected) ** 2 + (n_ctrl - expected) ** 2) / expected
    # For df=1, chi2 p-value = erfc(sqrt(chi2/2))
    p_val = float(erfc(sqrt(chi2 / 2.0)))
    return {
        "n_treatment": int(n_treat),
        "n_control": int(n_ctrl),
        "share_treatment_pct": round(n_treat / total * 100.0, 2),
        "share_control_pct": round(n_ctrl / total * 100.0, 2),
        "chi2_stat": round(float(chi2), 4),
        "p_value": round(p_val, 4),
        "srm_detected": bool(p_val < 0.01),
    }


def analyze_experiment(city: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    """Run complete free-delivery experiment analysis using all assigned users."""
    city_sql = " AND city_clean = ?" if (city and city != "All") else ""
    params = [city] if (city and city != "All") else []

    with get_connection(db_path) as con:
        users = con.execute(
            f"SELECT * FROM experiment_users WHERE 1=1 {city_sql}",
            params,
        ).fetchdf()

        order_detail = con.execute(
            f"""
            SELECT
                experiment_group,
                COUNT(*) AS night_orders,
                AVG(gmv) AS aov,
                AVG(discount) AS avg_discount,
                AVG(delivery_fee) AS avg_delivery_fee,
                AVG(rider_cost_per_order) AS avg_rider_cost,
                AVG(net_revenue) AS avg_net_revenue,
                AVG(variable_cm) AS avg_variable_cm,
                SUM(refund_amt) / NULLIF(SUM(gmv), 0) * 100.0 AS refund_rate_pct,
                AVG(CASE WHEN on_time THEN 1.0 ELSE 0.0 END) * 100.0 AS on_time_pct
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            GROUP BY experiment_group
            ORDER BY experiment_group
            """,
            params,
        ).fetchdf()

        city_breakdown = con.execute(
            """
            SELECT
                city_clean AS city,
                experiment_group,
                COUNT(*) AS assigned_users,
                SUM(night_orders) AS night_orders,
                AVG(CAST(night_orders AS DOUBLE)) AS orders_per_user,
                AVG(CAST(has_night_order AS DOUBLE)) * 100.0 AS activation_rate_pct,
                AVG(night_gmv) AS night_gmv_per_user,
                AVG(night_variable_cm) AS variable_cm_per_user
            FROM experiment_users
            GROUP BY city_clean, experiment_group
            ORDER BY city_clean, experiment_group
            """
        ).fetchdf()

    treat = users.loc[users["experiment_group"] == "free_delivery"]
    ctrl = users.loc[users["experiment_group"] == "control"]

    primary = _welch_ttest(treat["night_orders"].to_numpy(dtype=float), ctrl["night_orders"].to_numpy(dtype=float))
    bootstrap_primary = _bootstrap_ci_diff(
        treat["night_orders"].to_numpy(dtype=float),
        ctrl["night_orders"].to_numpy(dtype=float),
        n_boot=800,
    )
    activation = _welch_ttest(
        treat["has_night_order"].to_numpy(dtype=float),
        ctrl["has_night_order"].to_numpy(dtype=float),
    )
    gmv_per_user = _welch_ttest(treat["night_gmv"].to_numpy(dtype=float), ctrl["night_gmv"].to_numpy(dtype=float))
    var_cm_per_user = _welch_ttest(
        treat["night_variable_cm"].to_numpy(dtype=float),
        ctrl["night_variable_cm"].to_numpy(dtype=float),
    )
    day_spillover = _welch_ttest(
        treat["day_orders"].to_numpy(dtype=float),
        ctrl["day_orders"].to_numpy(dtype=float),
    )
    srm = _srm_chi_square(len(treat), len(ctrl))

    # Build city-level lift pivot with Welch p-values (using full user table if unfiltered)
    city_rows: list[dict[str, Any]] = []
    with get_connection(db_path) as con:
        all_users_df = con.execute("SELECT city_clean, experiment_group, night_orders, night_variable_cm FROM experiment_users").fetchdf()
    for c_name, grp in city_breakdown.groupby("city"):
        g = {r["experiment_group"]: r for _, r in grp.iterrows()}
        if "free_delivery" in g and "control" in g:
            fd_opu = float(g["free_delivery"]["orders_per_user"])
            ct_opu = float(g["control"]["orders_per_user"])
            fd_cm = float(g["free_delivery"]["variable_cm_per_user"])
            ct_cm = float(g["control"]["variable_cm_per_user"])
            c_sub = all_users_df.loc[all_users_df["city_clean"] == c_name]
            t_arr = c_sub.loc[c_sub["experiment_group"] == "free_delivery", "night_orders"].to_numpy(dtype=float)
            c_arr = c_sub.loc[c_sub["experiment_group"] == "control", "night_orders"].to_numpy(dtype=float)
            c_test = _welch_ttest(t_arr, c_arr)
            city_rows.append({
                "city": c_name,
                "control_users": int(g["control"]["assigned_users"]),
                "treatment_users": int(g["free_delivery"]["assigned_users"]),
                "control_orders_per_user": round(ct_opu, 4),
                "treatment_orders_per_user": round(fd_opu, 4),
                "order_lift_pct": round((fd_opu - ct_opu) / ct_opu * 100.0, 2) if ct_opu else 0.0,
                "order_p_value": round(float(c_test["p_value"]), 5),
                "control_var_cm_per_user": round(ct_cm, 2),
                "treatment_var_cm_per_user": round(fd_cm, 2),
                "var_cm_diff_per_user": round(fd_cm - ct_cm, 2),
                "control_activation_pct": round(float(g["control"]["activation_rate_pct"]), 2),
                "treatment_activation_pct": round(float(g["free_delivery"]["activation_rate_pct"]), 2),
            })
    city_pivot = pd.DataFrame(city_rows).sort_values("order_lift_pct", ascending=False).reset_index(drop=True)

    # Repeat frequency conditional on >=1 night order
    t_act = treat.loc[treat["night_orders"] >= 1, "night_orders"]
    c_act = ctrl.loc[ctrl["night_orders"] >= 1, "night_orders"]
    orders_per_active_t = float(t_act.mean()) if len(t_act) else 0.0
    orders_per_active_c = float(c_act.mean()) if len(c_act) else 0.0

    # Summary group table
    group_summary = pd.DataFrame([
        {
            "group": "control",
            "assigned_users": int(len(ctrl)),
            "night_orders": int(ctrl["night_orders"].sum()),
            "zero_order_users": int((ctrl["night_orders"] == 0).sum()),
            "orders_per_user": round(primary["mean_control"], 4),
            "activation_rate_pct": round(activation["mean_control"] * 100.0, 2),
            "orders_per_active_user": round(orders_per_active_c, 3),
            "night_gmv_per_user": round(gmv_per_user["mean_control"], 2),
            "variable_cm_per_user": round(var_cm_per_user["mean_control"], 2),
        },
        {
            "group": "free_delivery",
            "assigned_users": int(len(treat)),
            "night_orders": int(treat["night_orders"].sum()),
            "zero_order_users": int((treat["night_orders"] == 0).sum()),
            "orders_per_user": round(primary["mean_treatment"], 4),
            "activation_rate_pct": round(activation["mean_treatment"] * 100.0, 2),
            "orders_per_active_user": round(orders_per_active_t, 3),
            "night_gmv_per_user": round(gmv_per_user["mean_treatment"], 2),
            "variable_cm_per_user": round(var_cm_per_user["mean_treatment"], 2),
        },
    ])

    limitations = [
        "Assignment occurs at user level (not store/city level); cannibalization or rider supply contention across groups cannot be fully ruled out.",
        "Experiment covers the first 8 weeks post-launch (28 Sep – 22 Nov 2026); novelty effects vs long-term habit formation require a longer holdout.",
        "Free delivery waives ₹25/order completely rather than testing minimum-order-value (MOV) thresholds (e.g., free delivery above ₹599).",
        "No pre-launch night-order baseline exists (night launched Week 9), so variance reduction (CUPED) uses only randomization balance.",
        "Because fixed store-night costs are shared across groups, per-user margin comparison uses variable contribution margin (before fixed store cost).",
    ]

    return {
        "filter_city": city or "All",
        "total_assigned_users": int(len(users)),
        "primary_orders_per_user": primary,
        "bootstrap_primary_ci": bootstrap_primary,
        "activation_rate": activation,
        "orders_per_active_user": {
            "treatment": round(orders_per_active_t, 3),
            "control": round(orders_per_active_c, 3),
            "lift_pct": round((orders_per_active_t - orders_per_active_c) / orders_per_active_c * 100.0, 2)
            if orders_per_active_c else 0.0,
        },
        "gmv_per_user": gmv_per_user,
        "variable_cm_per_user": var_cm_per_user,
        "day_spillover": day_spillover,
        "srm_check": srm,
        "group_summary": group_summary,
        "order_unit_economics": order_detail,
        "city_breakdown": city_pivot,
        "limitations": limitations,
    }
