"""Free-delivery A/B experiment statistical and unit-economics analysis."""

from __future__ import annotations

from math import erfc, exp, pi, sqrt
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


def _chi2_df3_sf(x: float) -> float:
    """Exact survival function P(chi2_df3 >= x) without scipy dependency."""
    if x <= 0:
        return 1.0
    return float(erfc(sqrt(x / 2.0)) + sqrt(2.0 * x / pi) * exp(-x / 2.0))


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
        pre_launch_df = con.execute(
            f"""
            SELECT customer_id, COUNT(*) AS pre_orders
            FROM delivered_orders
            WHERE since_launch = FALSE {city_sql}
            GROUP BY customer_id
            """,
            params,
        ).fetchdf()
        weekly_night_df = con.execute(
            f"""
            SELECT customer_id, (week_num - 8) AS launch_week, COUNT(*) AS n_orders
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            GROUP BY 1, 2
            """,
            params,
        ).fetchdf()
        night_orders_raw = con.execute(
            f"""
            SELECT experiment_group, city_clean, (week_num - 8) AS launch_week, gmv, variable_cm
            FROM delivered_orders
            WHERE since_launch = TRUE AND is_night = TRUE {city_sql}
            """,
            params,
        ).fetchdf()
        post_user_cm = con.execute(
            f"""
            SELECT customer_id,
                   SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS post_day_orders,
                   SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS post_night_orders,
                   SUM(variable_cm) AS post_total_var_cm
            FROM delivered_orders
            WHERE since_launch = TRUE {city_sql}
            GROUP BY customer_id
            """,
            params,
        ).fetchdf()
        store_cnt_df = con.execute(
            "SELECT city_clean AS city, COUNT(*) AS night_stores FROM stores WHERE night_enabled = TRUE GROUP BY city_clean"
        ).fetchdf()

    # Pre-launch W1-W8 day-order balance check & city-mix chi-square
    eu_bal = users[["customer_id", "experiment_group", "city_clean"]].merge(
        pre_launch_df, on="customer_id", how="left"
    ).fillna({"pre_orders": 0.0})
    pre_balance = _welch_ttest(
        eu_bal.loc[eu_bal["experiment_group"] == "free_delivery", "pre_orders"].to_numpy(dtype=float),
        eu_bal.loc[eu_bal["experiment_group"] == "control", "pre_orders"].to_numpy(dtype=float),
    )
    city_ct = pd.crosstab(all_users_df["city_clean"], all_users_df["experiment_group"]).to_numpy(dtype=float)
    row_sums = city_ct.sum(axis=1, keepdims=True)
    col_sums = city_ct.sum(axis=0, keepdims=True)
    expected_ct = row_sums @ col_sums / city_ct.sum()
    city_chi2 = float(((city_ct - expected_ct) ** 2 / expected_ct).sum())
    city_p = _chi2_df3_sf(city_chi2)
    balance_checks = pd.DataFrame([
        {
            "check": "Group split (SRM, 50/50)",
            "statistic": f"χ² = {srm['chi2_stat']:.4f} (df=1)",
            "detail": f"{srm['n_treatment']:,} vs {srm['n_control']:,} ({srm['share_treatment_pct']:.2f}% / {srm['share_control_pct']:.2f}%)",
            "p_value": round(srm["p_value"], 4),
            "status": "PASS" if srm["p_value"] >= 0.01 else "ALERT",
        },
        {
            "check": "City mix balance",
            "statistic": f"χ² = {city_chi2:.4f} (df=3)",
            "detail": "4 canonical cities",
            "p_value": round(city_p, 4),
            "status": "PASS" if city_p >= 0.01 else "ALERT",
        },
        {
            "check": "Pre-launch orders/user (W1–W8 day)",
            "statistic": f"t = {pre_balance['t_stat']:.3f}",
            "detail": f"{pre_balance['mean_treatment']:.4f} vs {pre_balance['mean_control']:.4f}",
            "p_value": round(pre_balance["p_value"], 4),
            "status": "PASS" if pre_balance["p_value"] >= 0.05 else "ALERT",
        },
    ])

    # Weekly novelty-decay analysis (Launch Weeks 1–8 = Dataset Weeks 9–16)
    weekly_rows: list[dict[str, Any]] = []
    base_u = users[["customer_id", "experiment_group"]]
    for wk in range(1, 9):
        sub = weekly_night_df.loc[weekly_night_df["launch_week"] == wk, ["customer_id", "n_orders"]]
        m = base_u.merge(sub, on="customer_id", how="left").fillna({"n_orders": 0.0})
        a = m.loc[m["experiment_group"] == "free_delivery", "n_orders"].to_numpy(dtype=float)
        b = m.loc[m["experiment_group"] == "control", "n_orders"].to_numpy(dtype=float)
        wt = _welch_ttest(a, b)
        weekly_rows.append({
            "launch_week": wk,
            "week_label": f"W{wk}",
            "treat_orders": int(a.sum()),
            "ctrl_orders": int(b.sum()),
            "treat_orders_per_user": round(wt["mean_treatment"], 4),
            "ctrl_orders_per_user": round(wt["mean_control"], 4),
            "lift_pct": round(wt["lift_pct"], 2),
            "ci_95_low_pct": round(wt["ci_95_lift_low_pct"], 2),
            "ci_95_high_pct": round(wt["ci_95_lift_high_pct"], 2),
            "p_value": round(wt["p_value"], 5),
        })
    weekly_lift_df = pd.DataFrame(weekly_rows)

    sub78 = weekly_night_df.loc[weekly_night_df["launch_week"].isin([7, 8])].groupby("customer_id", as_index=False)["n_orders"].sum()
    m78 = base_u.merge(sub78, on="customer_id", how="left").fillna({"n_orders": 0.0})
    late_w78 = _welch_ttest(
        m78.loc[m78["experiment_group"] == "free_delivery", "n_orders"].to_numpy(dtype=float),
        m78.loc[m78["experiment_group"] == "control", "n_orders"].to_numpy(dtype=float),
    )

    t_ord = night_orders_raw.loc[night_orders_raw["experiment_group"] == "free_delivery"]
    c_ord = night_orders_raw.loc[night_orders_raw["experiment_group"] == "control"]
    night_aov_test = _welch_ttest(t_ord["gmv"].to_numpy(dtype=float), c_ord["gmv"].to_numpy(dtype=float))
    night_cm_po_test = _welch_ttest(t_ord["variable_cm"].to_numpy(dtype=float), c_ord["variable_cm"].to_numpy(dtype=float))

    eu_post = users[["customer_id", "experiment_group"]].merge(post_user_cm, on="customer_id", how="left").fillna(0.0)
    total_cm_user_test = _welch_ttest(
        eu_post.loc[eu_post["experiment_group"] == "free_delivery", "post_total_var_cm"].to_numpy(dtype=float),
        eu_post.loc[eu_post["experiment_group"] == "control", "post_total_var_cm"].to_numpy(dtype=float),
    )
    readout_table = pd.DataFrame([
        {
            "measure": "Conversion (any night order)",
            "control": f"{activation['mean_control']*100:.2f}%",
            "treatment": f"{activation['mean_treatment']*100:.2f}%",
            "effect": f"{(activation['abs_diff']*100):+.2f} pp",
            "ci_95": f"[{activation['ci_95_low']*100:+.2f}, {activation['ci_95_high']*100:+.2f}] pp",
            "p_value": round(activation["p_value"], 4),
        },
        {
            "measure": "Night orders per assigned user (8w avg)",
            "control": f"{primary['mean_control']:.4f}",
            "treatment": f"{primary['mean_treatment']:.4f}",
            "effect": f"{primary['lift_pct']:+.2f}%",
            "ci_95": f"[{primary['ci_95_lift_low_pct']:+.2f}%, {primary['ci_95_lift_high_pct']:+.2f}%]",
            "p_value": round(primary["p_value"], 6),
        },
        {
            "measure": "Night orders per user (W7–W8 pooled)",
            "control": f"{late_w78['mean_control']:.4f}",
            "treatment": f"{late_w78['mean_treatment']:.4f}",
            "effect": f"{late_w78['lift_pct']:+.2f}%",
            "ci_95": f"[{late_w78['ci_95_lift_low_pct']:+.2f}%, {late_w78['ci_95_lift_high_pct']:+.2f}%]",
            "p_value": round(late_w78["p_value"], 4),
        },
        {
            "measure": "Night AOV (GMV / order)",
            "control": f"₹{night_aov_test['mean_control']:,.2f}",
            "treatment": f"₹{night_aov_test['mean_treatment']:,.2f}",
            "effect": f"₹{night_aov_test['abs_diff']:+.2f}",
            "ci_95": f"[₹{night_aov_test['ci_95_low']:+.2f}, ₹{night_aov_test['ci_95_high']:+.2f}]",
            "p_value": round(night_aov_test["p_value"], 4),
        },
        {
            "measure": "Night margin/order (before store cost)",
            "control": f"₹{night_cm_po_test['mean_control']:.2f}",
            "treatment": f"₹{night_cm_po_test['mean_treatment']:.2f}",
            "effect": f"₹{night_cm_po_test['abs_diff']:+.2f}",
            "ci_95": f"[₹{night_cm_po_test['ci_95_low']:+.2f}, ₹{night_cm_po_test['ci_95_high']:+.2f}]",
            "p_value": round(night_cm_po_test["p_value"], 6),
        },
        {
            "measure": "Day + night margin/user (before store cost)",
            "control": f"₹{total_cm_user_test['mean_control']:.2f}",
            "treatment": f"₹{total_cm_user_test['mean_treatment']:.2f}",
            "effect": f"₹{total_cm_user_test['abs_diff']:+.2f}",
            "ci_95": f"[₹{total_cm_user_test['ci_95_low']:+.2f}, ₹{total_cm_user_test['ci_95_high']:+.2f}]",
            "p_value": round(total_cm_user_test["p_value"], 4),
        },
    ])

    has_night_mask = eu_post["post_night_orders"] >= 1
    daytime_habit = {
        "with_night_avg_day_orders": round(float(eu_post.loc[has_night_mask, "post_day_orders"].mean()), 3),
        "with_night_users": int(has_night_mask.sum()),
        "without_night_avg_day_orders": round(float(eu_post.loc[~has_night_mask, "post_day_orders"].mean()), 3),
        "without_night_users": int((~has_night_mask).sum()),
    }

    w58_ctrl = night_orders_raw.loc[(night_orders_raw["launch_week"] >= 5) & (night_orders_raw["experiment_group"] == "control")]
    if not w58_ctrl.empty:
        cf_agg = w58_ctrl.groupby("city_clean", as_index=False).agg(
            ctrl_orders_w58=("gmv", "count"),
            ctrl_var_cm_po=("variable_cm", "mean"),
        ).rename(columns={"city_clean": "city"})
        ctrl_share_df = all_users_df.groupby("city_clean").apply(
            lambda g: float((g["experiment_group"] == "control").mean()), include_groups=False
        ).reset_index(name="ctrl_share").rename(columns={"city_clean": "city"})
        cf = cf_agg.merge(ctrl_share_df, on="city").merge(store_cnt_df, on="city")
        cf["est_orders_100pct"] = (cf["ctrl_orders_w58"] / cf["ctrl_share"]).round(0).astype(int)
        cf["store_cost_w58"] = cf["night_stores"] * 28 * 2300.0
        cf["est_cm_total"] = (cf["est_orders_100pct"] * cf["ctrl_var_cm_po"] - cf["store_cost_w58"]).round(0)
        cf["est_cm_per_order"] = (cf["est_cm_total"] / cf["est_orders_100pct"]).round(2)
        counterfactual_w58 = cf.sort_values("est_cm_per_order", ascending=False).reset_index(drop=True)
    else:
        counterfactual_w58 = pd.DataFrame()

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
        "Experiment covers the first 8 weeks post-launch (28 Sep – 22 Nov 2026); the headline +14.85% lift is inflated by novelty decay and drops to +3.67% (95% CI: -2.30% to +9.63%, p = 0.2287) in pooled Weeks 7–8.",
        "Free delivery waives ₹25/order completely rather than testing minimum-order-value (MOV) thresholds (e.g., free delivery above ₹599).",
        "W1–W8 pre-launch day orders DO exist as a balanced pre-launch covariate (p = 0.8257) and can support CUPED variance reduction; no pre-launch night-order history exists because night launched in Week 9.",
        "Removing an existing free-delivery perk may cause short-term churn beyond never having offered it; monitor Bengaluru & Mumbai closely after sunset.",
        "Because fixed store-night costs are shared across groups, per-user margin comparison uses variable contribution margin (before fixed store cost).",
    ]

    return {
        "filter_city": city or "All",
        "total_assigned_users": int(len(users)),
        "primary_orders_per_user": primary,
        "bootstrap_primary_ci": bootstrap_primary,
        "late_period_w78": late_w78,
        "weekly_lift": weekly_lift_df,
        "readout_table": readout_table,
        "balance_checks": balance_checks,
        "daytime_habit": daytime_habit,
        "counterfactual_w58": counterfactual_w58,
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
