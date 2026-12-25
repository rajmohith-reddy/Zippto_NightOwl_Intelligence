"""All 7 dashboard modules for Zippto NightOwl Intelligence."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import streamlit as st

from src import config
from src.ai.analyst import _resolve_llm_config, ask_nightowl
from src.analytics.customers import get_customer_intelligence
from src.analytics.experiment import analyze_experiment
from src.analytics.operations import (
    get_hour_band_city_margin,
    get_night_mov_curve,
    get_promo_performance,
    get_rider_utilization,
)
from src.analytics.queries import (
    compute_mandatory_answers,
    get_city_performance,
    get_daily_night_trend,
    get_dq_before_after_table,
    get_executive_summary,
    get_hourly_distribution,
    get_refund_analysis,
    get_store_night_performance,
    get_weekly_trends,
    load_dq_summary,
)
from src.analytics.scenarios import (
    ScenarioInputs,
    simulate_mov_threshold,
    simulate_night_scenario,
    simulate_store_closures,
)
from src.dashboard.styles import fmt_inr, render_callout, render_kpi_card, render_page_hero
from src.visualization import charts


@st.cache_data(show_spinner=False)
def _cached_summary(city: str, since_launch: bool) -> dict[str, Any]:
    return get_executive_summary(city=city, since_launch_only=since_launch)


@st.cache_data(show_spinner=False)
def _cached_city_perf(period: str, since_launch: bool) -> pd.DataFrame:
    return get_city_performance(period=period, since_launch_only=since_launch)


@st.cache_data(show_spinner=False)
def _cached_hourly(city: str, since_launch: bool) -> pd.DataFrame:
    return get_hourly_distribution(city=city, since_launch_only=since_launch)


@st.cache_data(show_spinner=False)
def _cached_weekly(city: str) -> pd.DataFrame:
    return get_weekly_trends(city=city)


@st.cache_data(show_spinner=False)
def _cached_stores(city: str) -> pd.DataFrame:
    return get_store_night_performance(city=city)


@st.cache_data(show_spinner=False)
def _cached_daily_night(city: str) -> pd.DataFrame:
    return get_daily_night_trend(city=city)


@st.cache_data(show_spinner=False)
def _cached_refunds(city: str) -> dict[str, Any]:
    return get_refund_analysis(city=city)


@st.cache_data(show_spinner=False)
def _cached_customers(city: str) -> dict[str, Any]:
    return get_customer_intelligence(city=city)


@st.cache_data(show_spinner=False)
def _cached_experiment(city: str) -> dict[str, Any]:
    return analyze_experiment(city=city)


@st.cache_data(show_spinner=False)
def _cached_answers() -> list[dict[str, Any]]:
    return compute_mandatory_answers(persist=False)


@st.cache_data(show_spinner=False)
def _cached_dq() -> dict[str, Any]:
    return load_dq_summary()


@st.cache_data(show_spinner=False)
def _cached_riders(city: str) -> dict[str, Any]:
    return get_rider_utilization(city=city)


@st.cache_data(show_spinner=False)
def _cached_promos(city: str) -> pd.DataFrame:
    return get_promo_performance(city=city)


@st.cache_data(show_spinner=False)
def _cached_mov_curve(city: str) -> pd.DataFrame:
    return get_night_mov_curve(city=city)


@st.cache_data(show_spinner=False)
def _cached_hour_band_city(city: str, week_range: tuple[int, int], exp_group: str) -> pd.DataFrame:
    return get_hour_band_city_margin(city=city, week_range=week_range, experiment_group=exp_group)


@st.cache_data(show_spinner=False)
def _cached_dq_table() -> pd.DataFrame:
    return get_dq_before_after_table()


# ---------------------------------------------------------------------------
# 1. OVERVIEW
# ---------------------------------------------------------------------------
def render_overview(
    city_filter: str,
    hour_band_filter: str = "All",
    week_range: tuple[int, int] = (9, 16),
    exp_group_filter: str = "All",
) -> None:
    render_page_hero(
        "Executive Intelligence",
        "Zippto NightOwl Command Center",
        "Verified performance across Bengaluru, Mumbai, Gurugram, and Hyderabad — including active global filters for City, Hour Band, Week Range, and Experiment Arm.",
    )

    hb_df = _cached_hour_band_city(city_filter, week_range, exp_group_filter)
    hb_slice = hb_df if hour_band_filter == "All" else hb_df.loc[hb_df["hour_band"] == hour_band_filter]
    if not hb_slice.empty:
        s_orders = int(hb_slice["orders"].sum())
        s_cm = float(hb_slice["cm_total"].sum())
        s_cm_po = s_cm / s_orders if s_orders else 0.0
        st.caption(
            f"**Active Slice:** City=`{city_filter}` · Hour Band=`{hour_band_filter}` · "
            f"Weeks=`W{week_range[0]}–W{week_range[1]}` · Group=`{exp_group_filter}` → "
            f"**{s_orders:,} orders** · Total CM **₹{s_cm:,.0f}** (**₹{s_cm_po:+.2f}/order**)"
        )

    scope_col, _ = st.columns([2, 3])
    with scope_col:
        window_mode = st.segmented_control(
            "Time Window",
            options=["Since Launch (W9–W16)", "All 16 Weeks (W1–W16)"],
            default="Since Launch (W9–W16)",
            label_visibility="collapsed",
        ) or "Since Launch (W9–W16)"
    since_launch = window_mode.startswith("Since")

    s = _cached_summary(city_filter, since_launch)
    night = s["by_period"].get("Night", {})
    day = s["by_period"].get("Day", {})

    # Top KPI strip
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card(
            "Delivered Orders",
            f"{s['orders']:,}",
            f"Night: {s['night_orders']:,} ({s['night_share_pct']:.2f}%)",
            "accent",
        )
    with c2:
        render_kpi_card(
            "Net GMV",
            fmt_inr(s["net_gmv"]),
            f"Refunds: {fmt_inr(s['refunds'])} ({s['refund_rate_pct']:.2f}%)",
            "neutral",
        )
    with c3:
        n_cm = night.get("cm_per_order", 0.0)
        render_kpi_card(
            "Night CM / Order",
            f"₹{n_cm:+.2f}",
            f"Total: {fmt_inr(night.get('cm_total', 0.0))}",
            "pos" if n_cm >= 0 else "neg",
        )
    with c4:
        d_cm = day.get("cm_per_order", 0.0)
        render_kpi_card(
            "Day CM / Order",
            f"₹{d_cm:+.2f}",
            f"Total: {fmt_inr(day.get('cm_total', 0.0))}",
            "pos" if d_cm >= 0 else "neg",
        )
    with c5:
        render_kpi_card(
            "On-Time Delivery",
            f"{s['on_time_pct']:.1f}%",
            f"Night {night.get('on_time_pct', 0):.1f}% vs Day {day.get('on_time_pct', 0):.1f}%",
            "warn",
        )

    st.markdown("<div class='section-head'>Business Alerts & Key Signals</div>", unsafe_allow_html=True)
    sl_city_night = _cached_city_perf("Night", True)
    if city_filter != "All":
        sl_city_night = sl_city_night.loc[sl_city_night["city"] == city_filter]
    worst_c = sl_city_night.sort_values("cm_per_order").iloc[0]
    ex_alert = _cached_experiment(city_filter)
    ep, ecm = ex_alert["primary_orders_per_user"], ex_alert["variable_cm_per_user"]
    a1, a2, a3 = st.columns(3)
    with a1:
        render_callout(
            "⚠ Unit-Economics Alert — Night Margin Negative" if night.get("cm_per_order", 0) < 0 else "Unit-Economics Status — Night Positive",
            f"Night orders ({city_filter}) net <b>₹{night.get('cm_per_order', 0):+.2f}/order</b> after ₹{night.get('avg_rider_cost', 0):.0f} rider cost and "
            f"₹{night.get('avg_store_cost_per_order', 0):.2f}/order fixed store cost ({fmt_inr(night.get('night_store_cost', 0))} total). "
            f"{worst_c['city']} is lowest at <b>₹{worst_c['cm_per_order']:+.2f}/order</b>.",
            "danger" if night.get("cm_per_order", 0) < 0 else "success",
        )
    with a2:
        render_callout(
            "🔍 SLA Paradox — Faster Promise, Not Faster Riders",
            f"Night on-time ({night.get('on_time_pct', 0):.1f}%) beats Day ({day.get('on_time_pct', 0):.1f}%) because the "
            f"promised SLA is <b>{night.get('avg_promised_min', 15):.0f} min at night vs {day.get('avg_promised_min', 10):.0f} min during day</b>. "
            f"Actual delivery is slower at night ({night.get('avg_delivered_min', 0):.2f}m vs {day.get('avg_delivered_min', 0):.2f}m).",
            "info",
        )
    with a3:
        render_callout(
            f"🧪 Free-Delivery Paradox — {ep['lift_pct']:+.1f}% Volume, {ecm['lift_pct']:+.1f}% Margin",
            f"Free delivery ({city_filter}) lifts night orders/user from <b>{ep['mean_control']:.4f} → {ep['mean_treatment']:.4f}</b>, "
            f"but waiving ₹25 reduces variable CM/assigned user from <b>₹{ecm['mean_control']:.2f} → ₹{ecm['mean_treatment']:.2f}</b> "
            f"(₹{ecm['abs_diff']:+.2f}/user).",
            "default",
        )

    # Trend + City Net GMV
    col_l, col_r = st.columns([3, 2])
    with col_l:
        st.plotly_chart(charts.chart_weekly_orders_trend(_cached_weekly(city_filter)), width="stretch")
    with col_r:
        city_df = _cached_city_perf("All", since_launch)
        st.plotly_chart(charts.chart_city_net_gmv(city_df), width="stretch")

    # Night vs Day Waterfall + Summary Table
    col_w, col_t = st.columns([1.25, 1.0])
    with col_w:
        if night:
            st.plotly_chart(
                charts.chart_unit_economics_waterfall(night, "Night Unit Economics Bridge (₹ / Order)"),
                width="stretch",
            )
    with col_t:
        st.markdown("<div class='section-head'>Night vs Day Scorecard (Since Launch)</div>", unsafe_allow_html=True)
        sl_s = _cached_summary(city_filter, True)
        n_sl = sl_s["by_period"].get("Night", {})
        d_sl = sl_s["by_period"].get("Day", {})
        comp_rows = [
            ("Delivered Orders", f"{n_sl.get('orders', 0):,}", f"{d_sl.get('orders', 0):,}"),
            ("Net GMV", fmt_inr(n_sl.get("net_gmv", 0)), fmt_inr(d_sl.get("net_gmv", 0))),
            ("AOV (GMV)", f"₹{n_sl.get('aov', 0):,.2f}", f"₹{d_sl.get('aov', 0):,.2f}"),
            ("Avg Discount", f"₹{n_sl.get('avg_discount', 0):.2f}", f"₹{d_sl.get('avg_discount', 0):.2f}"),
            ("Avg Delivery Fee", f"₹{n_sl.get('avg_delivery_fee', 0):.2f}", f"₹{d_sl.get('avg_delivery_fee', 0):.2f}"),
            ("Rider Cost / Order", f"₹{n_sl.get('avg_rider_cost', 0):.2f}", f"₹{d_sl.get('avg_rider_cost', 0):.2f}"),
            ("Store Cost / Order", f"₹{n_sl.get('avg_store_cost_per_order', 0):.2f}", "₹0.00"),
            ("CM / Order (Official)", f"₹{n_sl.get('cm_per_order', 0):+.2f}", f"₹{d_sl.get('cm_per_order', 0):+.2f}"),
            ("On-Time %", f"{n_sl.get('on_time_pct', 0):.2f}%", f"{d_sl.get('on_time_pct', 0):.2f}%"),
            ("Promised / Delivered (m)", f"{n_sl.get('avg_promised_min', 0):.0f}m / {n_sl.get('avg_delivered_min', 0):.2f}m", f"{d_sl.get('avg_promised_min', 0):.0f}m / {d_sl.get('avg_delivered_min', 0):.2f}m"),
            ("Refund Rate (GMV %)", f"{n_sl.get('refund_rate_pct', 0):.2f}%", f"{d_sl.get('refund_rate_pct', 0):.2f}%"),
        ]
        st.dataframe(
            pd.DataFrame(comp_rows, columns=["Metric", "Night (00–04 IST)", "Day (04–24 IST)"]),
            hide_index=True,
            width="stretch",
            height=410,
        )


# ---------------------------------------------------------------------------
# 2. NIGHT OPERATIONS
# ---------------------------------------------------------------------------
def render_night_operations(
    city_filter: str,
    hour_band_filter: str = "All",
    week_range: tuple[int, int] = (9, 16),
    exp_group_filter: str = "All",
) -> None:
    render_page_hero(
        "Operations & Unit Economics",
        "Night Operations Intelligence",
        "Hourly demand, hour-band × city margin matrix, store-night fixed-cost dilution, rider utilization, promo ROI, and refund reconciliation.",
    )

    s = _cached_summary(city_filter, True)
    night = s["by_period"].get("Night", {})
    day = s["by_period"].get("Day", {})
    city_night = _cached_city_perf("Night", True)
    stores_df = _cached_stores(city_filter)
    ref_data = _cached_refunds(city_filter)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Night Store Cost", fmt_inr(night.get("night_store_cost", 0)), f"₹{night.get('avg_store_cost_per_order', 0):.2f} / night order", "warn")
    with k2:
        render_kpi_card("Night Rider Cost", f"₹{night.get('avg_rider_cost', 0):.0f} / order", "vs ₹34–42 during day", "accent")
    with k3:
        worst_row = city_night.sort_values("cm_per_order").iloc[0]
        render_kpi_card("Most Negative City", worst_row["city"], f"₹{worst_row['cm_per_order']:+.2f} / night order", "neg")
    with k4:
        ref_n = night.get("refund_rate_pct", 0)
        ref_d = day.get("refund_rate_pct", 0)
        render_kpi_card("Night Refund Rate", f"{ref_n:.2f}%", f"{ref_n/ref_d:.2f}× Day ({ref_d:.2f}%)" if ref_d else "", "neg")

    # Hourly & SLA paradox
    col1, col2 = st.columns([1.45, 1.0])
    with col1:
        st.plotly_chart(charts.chart_hourly_orders(_cached_hourly(city_filter, True)), width="stretch")
    with col2:
        st.plotly_chart(charts.chart_sla_comparison(night, day), width="stretch")

    # City CM & Store Density
    col3, col4 = st.columns([1.0, 1.35])
    with col3:
        st.plotly_chart(charts.chart_night_cm_by_city(city_night), width="stretch")
    with col4:
        st.plotly_chart(charts.chart_store_density_scatter(stores_df), width="stretch")

    # Daily night trend & refund trap
    col5, col6 = st.columns([1.3, 1.0])
    with col5:
        st.plotly_chart(charts.chart_daily_night_cm(_cached_daily_night(city_filter)), width="stretch")
    with col6:
        st.plotly_chart(charts.chart_refund_comparison(ref_data["naive_comparison"]), width="stretch")

    # Hour-Band × City Margin Matrix (respects global filters)
    st.markdown(
        f"<div class='section-head'>Margin by Hour Band × City (W{week_range[0]}–W{week_range[1]}, Group: {exp_group_filter})</div>",
        unsafe_allow_html=True,
    )
    hb_all = _cached_hour_band_city(city_filter, week_range, exp_group_filter)
    hb_disp = hb_all if hour_band_filter == "All" else hb_all.loc[hb_all["hour_band"] == hour_band_filter]
    if not hb_all.empty:
        hb_c1, hb_c2 = st.columns([1.05, 1.25])
        with hb_c1:
            st.plotly_chart(charts.chart_hour_band_city_cm(hb_disp if not hb_disp.empty else hb_all), width="stretch")
        with hb_c2:
            tbl = hb_disp[["hour_band", "city", "orders", "aov", "avg_rider_cost", "var_cm_per_order", "cm_per_order", "cm_total"]].copy()
            tbl.columns = ["Hour Band", "City", "Orders", "AOV (₹)", "Rider (₹)", "Var CM/Ord (₹)", "CM/Ord (₹)", "Total CM (₹)"]
            st.dataframe(
                tbl.style.format({
                    "AOV (₹)": "₹{:,.0f}",
                    "Rider (₹)": "₹{:.0f}",
                    "Var CM/Ord (₹)": "₹{:+.2f}",
                    "CM/Ord (₹)": "₹{:+.2f}",
                    "Total CM (₹)": "₹{:,.0f}",
                }),
                hide_index=True,
                width="stretch",
                height=310,
            )

    # Rider Utilization & Promo Code Paradox
    st.markdown("<div class='section-head'>Rider Utilization & Promo Code Impact</div>", unsafe_allow_html=True)
    ru = _cached_riders(city_filter)
    promo_df = _cached_promos(city_filter)
    col7, col8 = st.columns(2)
    with col7:
        st.plotly_chart(charts.chart_rider_utilization(ru["by_city"]), width="stretch")
        if ru["workload_ratio_max_min"] > 1.1:
            st.caption(
                f"Identical 60-rider city rosters create a **{ru['workload_ratio_max_min']:.2f}× workload gap** "
                "between highest and lowest night-demand cities."
            )
    with col8:
        st.plotly_chart(charts.chart_promo_comparison(promo_df), width="stretch")
        st.caption("`NIGHT15` & `SAVE15` generate zero AOV uplift while reducing variable CM/order by ~₹14.")

    st.markdown("<div class='section-head'>Night-Enabled Store Economics (All 56 Post-Launch Nights)</div>", unsafe_allow_html=True)
    disp = stores_df[[
        "store_id", "city", "nights_open", "zero_order_nights", "orders",
        "avg_orders_per_night", "store_cost", "store_cost_per_order", "cm_total", "cm_per_order",
    ]].copy()
    disp.columns = [
        "Store", "City", "Nights Open", "0-Order Nights", "Orders",
        "Avg/Night", "Fixed Store Cost (₹)", "Store Cost/Order (₹)", "Total CM (₹)", "CM/Order (₹)",
    ]
    st.dataframe(
        disp.style.format({
            "Avg/Night": "{:.1f}",
            "Fixed Store Cost (₹)": "₹{:,.0f}",
            "Store Cost/Order (₹)": "₹{:.2f}",
            "Total CM (₹)": "₹{:,.0f}",
            "CM/Order (₹)": "₹{:+.2f}",
        }),
        hide_index=True,
        width="stretch",
    )


# ---------------------------------------------------------------------------
# 3. CUSTOMER INTELLIGENCE
# ---------------------------------------------------------------------------
def render_customer_intelligence(city_filter: str) -> None:
    render_page_hero(
        "Retention & Segments",
        "Customer Intelligence",
        "Night repeat rate, behavioral frequency segments, AOV differences, day-to-night overlap, and cohort momentum.",
    )

    ci = _cached_customers(city_filter)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Night Customers", f"{ci['total_night_customers']:,}", f"{ci['night_penetration_pct']:.2f}% of assigned users", "accent")
    with k2:
        render_kpi_card("Night Repeat Rate", f"{ci['night_repeat_rate_pct']:.2f}%", f"{ci['repeat_night_customers']:,} placed 2+ orders", "pos")
    with k3:
        render_kpi_card("Avg Orders / Customer", f"{ci['avg_night_orders_per_customer']:.2f}", "Since launch (8 weeks)", "neutral")
    with k4:
        render_kpi_card("Avg Customer AOV", f"₹{ci['avg_customer_aov']:,.2f}", f"Avg total GMV: ₹{ci['avg_customer_gmv']:,.0f}", "neutral")

    render_callout(
        "⚠ Walkthrough Trap — Don't Over-Interpret 85.7% Cumulative Repeat",
        f"An <b>{ci['night_repeat_rate_pct']:.2f}% cumulative 8-week repeat rate</b> only means the customer placed 2+ orders across the whole 8-week window. "
        "Weekly active retention of the Week-1 night cohort averages <b>~32.3%</b> in any given later week (see cohort heatmap below), "
        "and total weekly night orders slipped from 3,946 (W9) to 3,538 (W16). Use <b>MOV & bundles</b> to strengthen basket economics alongside retention.",
        "info",
    )

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(charts.chart_customer_segments(ci["segments"]), width="stretch")
    with c2:
        st.plotly_chart(charts.chart_frequency_histogram(ci["frequency_distribution"]), width="stretch")

    c3, c4 = st.columns([1.3, 1.0])
    with c3:
        st.plotly_chart(charts.chart_weekly_customers(ci["weekly_customers"]), width="stretch")
    with c4:
        st.markdown("<div class='section-head'>Day & Night Customer Overlap</div>", unsafe_allow_html=True)
        ov = ci["day_night_overlap"].copy()
        ov["share_pct"] = (ov["customers"] / ov["customers"].sum() * 100.0).round(2)
        st.dataframe(
            ov.rename(columns={"customer_type": "Customer Type", "customers": "Customers", "share_pct": "Share (%)"}),
            hide_index=True,
            width="stretch",
        )
        st.markdown("<div class='section-head'>Repeat Rate by Experiment Group</div>", unsafe_allow_html=True)
        er = ci["experiment_repeat"][["experiment_group", "night_customers", "repeat_customers", "repeat_rate_pct", "avg_orders"]].copy()
        er.columns = ["Group", "Night Users", "Repeat Users", "Repeat %", "Avg Orders"]
        st.dataframe(er.style.format({"Repeat %": "{:.2f}%", "Avg Orders": "{:.2f}"}), hide_index=True, width="stretch")

    if not ci["cohort_matrix"].empty:
        st.plotly_chart(charts.chart_cohort_heatmap(ci["cohort_matrix"]), width="stretch")

    st.markdown("<div class='section-head'>Segment Economics & Repeat by City</div>", unsafe_allow_html=True)
    t1, t2 = st.columns([1.25, 1.0])
    with t1:
        seg = ci["segments"][["segment", "customers", "customer_share_pct", "orders", "gmv_share_pct", "avg_aov", "variable_cm"]].copy()
        seg.columns = ["Segment", "Customers", "User %", "Orders", "GMV %", "Avg AOV (₹)", "Var CM (₹)"]
        st.dataframe(
            seg.style.format({"User %": "{:.1f}%", "GMV %": "{:.1f}%", "Avg AOV (₹)": "₹{:,.0f}", "Var CM (₹)": "₹{:,.0f}"}),
            hide_index=True,
            width="stretch",
        )
    with t2:
        cr = ci["city_repeat"].copy()
        cr.columns = ["City", "Night Users", "Repeat Users", "Repeat %", "Avg Orders", "Avg AOV (₹)"]
        st.dataframe(cr.style.format({"Repeat %": "{:.2f}%", "Avg Orders": "{:.2f}", "Avg AOV (₹)": "₹{:,.0f}"}), hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# 4. EXPERIMENTS
# ---------------------------------------------------------------------------
def render_experiments(city_filter: str) -> None:
    render_page_hero(
        "Causal & Experiment Analysis",
        "Free-Delivery Experiment Intelligence",
        "Randomized A/B evaluation across all assigned users (zero-order users included in denominator), with statistical rigor and margin impact.",
    )

    ex = _cached_experiment(city_filter)
    p = ex["primary_orders_per_user"]
    act = ex["activation_rate"]
    cm = ex["variable_cm_per_user"]
    srm = ex["srm_check"]
    sp = ex["day_spillover"]

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Free Delivery Orders/User", f"{p['mean_treatment']:.4f}", f"n = {srm['n_treatment']:,} assigned", "accent")
    with k2:
        render_kpi_card("Control Orders/User", f"{p['mean_control']:.4f}", f"n = {srm['n_control']:,} assigned", "neutral")
    with k3:
        render_kpi_card("Order Lift (%)", f"{p['lift_pct']:+.2f}%", f"t = {p['t_stat']:.2f}, p = {p['p_value']:.2e}", "pos")
    with k4:
        render_kpi_card("Var CM Δ / User", f"₹{cm['abs_diff']:+.2f}", f"₹{cm['mean_treatment']:.2f} vs ₹{cm['mean_control']:.2f}", "neg")
    with k5:
        render_kpi_card(
            "SRM Check (50/50)",
            "PASS" if not srm["srm_detected"] else "ALERT",
            f"χ² = {srm['chi2_stat']:.2f}, p = {srm['p_value']:.3f}",
            "pos" if not srm["srm_detected"] else "neg",
        )

    boot = ex["bootstrap_primary_ci"]
    w78 = ex["late_period_w78"]
    dh = ex["daytime_habit"]
    render_callout(
        f"🚨 Key Finding — Free-Delivery Lift Faded to {w78['lift_pct']:+.1f}% by Weeks 7–8 (Novelty Effect)",
        f"The headline <b>{p['lift_pct']:+.2f}%</b> lift (Welch 95% CI [{p['ci_95_lift_low_pct']:+.2f}%, {p['ci_95_lift_high_pct']:+.2f}%] · "
        f"Bootstrap [{boot['boot_lift_low_pct']:+.2f}%, {boot['boot_lift_high_pct']:+.2f}%]) is inflated by early novelty: "
        f"<b>+36.6% in W1 down to ~0% by W8</b>. Pooled <b>Weeks 7–8</b> show <b>{w78['lift_pct']:+.2f}%</b> "
        f"(95% CI [{w78['ci_95_lift_low_pct']:+.2f}%, {w78['ci_95_lift_high_pct']:+.2f}%], p = {w78['p_value']:.4f}) — indistinguishable from zero. "
        f"Meanwhile, variable CM/assigned user drops <b>₹{cm['abs_diff']:+.2f} ({cm['lift_pct']:+.1f}%)</b>, and daytime orders are identical for night vs non-night users "
        f"(<b>{dh['with_night_avg_day_orders']:.3f} vs {dh['without_night_avg_day_orders']:.3f}</b>).",
        "danger",
    )

    st.plotly_chart(charts.chart_weekly_experiment_lift(ex["weekly_lift"]), width="stretch")

    r_col, b_col = st.columns([1.35, 1.0])
    with r_col:
        st.markdown("<div class='section-head'>Complete Experiment Readout (95% Confidence Intervals)</div>", unsafe_allow_html=True)
        rt = ex["readout_table"].copy()
        rt.columns = ["Measure (Free vs Control)", "Control", "Treatment", "Effect", "95% CI", "p-value"]
        st.dataframe(rt, hide_index=True, width="stretch")
    with b_col:
        st.markdown("<div class='section-head'>Randomization Balance Checks</div>", unsafe_allow_html=True)
        bc = ex["balance_checks"].copy()
        bc.columns = ["Check", "Statistic", "Detail", "p-value", "Status"]
        st.dataframe(bc, hide_index=True, width="stretch")

    if not ex["counterfactual_w58"].empty:
        st.plotly_chart(charts.chart_no_fd_counterfactual(ex["counterfactual_w58"]), width="stretch")
        st.caption("W5–W8 counterfactual applies control-group margin/order (₹25 fee) scaled to 100% of users vs actual fixed store-night cost (4 weeks × 28 nights × ₹2,300/store).")

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(charts.chart_experiment_paradox(ex["group_summary"], lift_pct=p["lift_pct"]), width="stretch")
    with c2:
        st.plotly_chart(charts.chart_experiment_cm(ex["group_summary"], cm_lift_pct=cm["lift_pct"]), width="stretch")

    st.plotly_chart(charts.chart_experiment_city_lift(ex["city_breakdown"]), width="stretch")
    with st.expander("City-Level Statistical Tests (Welch p-values)"):
        cb = ex["city_breakdown"][[
            "city", "control_users", "treatment_users",
            "control_orders_per_user", "treatment_orders_per_user",
            "order_lift_pct", "order_p_value", "var_cm_diff_per_user",
        ]].copy()
        cb.columns = [
            "City", "Ctrl Users", "Treat Users",
            "Ctrl Orders/User", "Treat Orders/User",
            "Lift (%)", "p-value", "Var CM Δ/User (₹)",
        ]
        st.dataframe(
            cb.style.format({
                "Ctrl Orders/User": "{:.4f}",
                "Treat Orders/User": "{:.4f}",
                "Lift (%)": "{:+.2f}%",
                "p-value": "{:.5f}",
                "Var CM Δ/User (₹)": "₹{:+.2f}",
            }),
            hide_index=True,
            width="stretch",
        )

    col_a, col_b = st.columns([1.3, 1.0])
    with col_a:
        st.markdown("<div class='section-head'>Group Summary (All Assigned Users)</div>", unsafe_allow_html=True)
        gs = ex["group_summary"].copy()
        gs.columns = [
            "Group", "Assigned Users", "Night Orders", "0-Order Users",
            "Orders/User", "Activation %", "Orders/Active", "GMV/User (₹)", "Var CM/User (₹)",
        ]
        st.dataframe(
            gs.style.format({
                "Orders/User": "{:.4f}",
                "Activation %": "{:.2f}%",
                "Orders/Active": "{:.3f}",
                "GMV/User (₹)": "₹{:,.2f}",
                "Var CM/User (₹)": "₹{:,.2f}",
            }),
            hide_index=True,
            width="stretch",
        )
        st.caption(
            f"Day-order spillover check: Free delivery {sp['mean_treatment']:.3f} vs Control {sp['mean_control']:.3f} "
            f"({sp['lift_pct']:+.2f}%, p = {sp['p_value']:.4f})."
        )
    with col_b:
        st.markdown("<div class='section-head'>Limitations & Caution</div>", unsafe_allow_html=True)
        for lim in ex["limitations"]:
            st.markdown(f"- {lim}")


# ---------------------------------------------------------------------------
# 5. DECISION LAB
# ---------------------------------------------------------------------------
def render_decision_lab(city_filter: str) -> None:
    render_page_hero(
        "Interactive Scenario Simulator",
        "NightOwl Decision Lab",
        "Stress-test unit economics, tiered MOV free-delivery thresholds, and specific store closures against the verified baseline.",
    )

    lab_mode = st.segmented_control(
        "Decision Lab Mode",
        options=["Unit-Economics Levers", "MOV Free-Delivery Threshold", "Store-by-Store Closure"],
        default="Unit-Economics Levers",
        label_visibility="collapsed",
    ) or "Unit-Economics Levers"

    if lab_mode == "MOV Free-Delivery Threshold":
        mov_df = _cached_mov_curve(city_filter)
        mc1, mc2 = st.columns([1.0, 2.0])
        with mc1:
            mov_t = st.slider("Free Delivery MOV Threshold (₹)", 0, 1000, 599, 25)
            below_fee = st.slider("Delivery Fee Below MOV (₹)", 0, 50, 25, 1)
            ret_pct = st.slider("Below-MOV Order Retention (%)", 50, 100, 95, 1)
        mres = simulate_mov_threshold(mov_t, float(below_fee), float(ret_pct), city_filter=city_filter)
        with mc2:
            k1, k2, k3, k4 = st.columns(4)
            with k1:
                render_kpi_card("Orders Qualifying Free", f"{mres['qualifying_share_pct']:.1f}%", f"Avg fee: ₹{mres['avg_realized_fee']:.2f}", "accent")
            with k2:
                render_kpi_card("Baseline Night CM", fmt_inr(mres["base_cm_total"]), f"{mres['base_orders']:,} orders", "neg" if mres["base_cm_total"] < 0 else "pos")
            with k3:
                render_kpi_card("Proposed Night CM", fmt_inr(mres["proposed_cm_total"]), f"₹{mres['proposed_cm_per_order']:+.2f}/order", "pos" if mres["proposed_cm_total"] >= 0 else "neg")
            with k4:
                render_kpi_card("CM Delta", fmt_inr(mres["cm_delta"]), f"{mres['proposed_orders']:,} orders", "pos" if mres["cm_delta"] >= 0 else "neg")
            st.plotly_chart(charts.chart_mov_curve(mov_df, active_threshold=mov_t), width="stretch")
        return

    if lab_mode == "Store-by-Store Closure":
        stores_df = _cached_stores(city_filter).sort_values("cm_per_order")
        default_close = stores_df.head(min(2, len(stores_df)))["store_id"].tolist()
        sc1, sc2 = st.columns([1.0, 2.0])
        with sc1:
            selected_close = st.multiselect(
                "Select Night-Enabled Stores to Close",
                options=stores_df["store_id"].tolist(),
                default=default_close,
                format_func=lambda sid: (
                    f"{sid} ({stores_df.loc[stores_df['store_id']==sid, 'city'].iloc[0]} · "
                    f"₹{stores_df.loc[stores_df['store_id']==sid, 'cm_per_order'].iloc[0]:+.1f}/ord)"
                ),
            )
            recap_pct = st.slider("Nearby-Store Demand Recapture (%)", 0, 100, 35, 5)
        sres = simulate_store_closures(selected_close, float(recap_pct), city_filter=city_filter)
        with sc2:
            k1, k2, k3, k4 = st.columns(4)
            with k1:
                render_kpi_card("Fixed Store Cost Saved", fmt_inr(sres["saved_store_cost"]), f"{sres['closed_count']} closed · {sres['open_count']} open", "pos")
            with k2:
                render_kpi_card("Orders Lost (Net)", f"{sres['orders_lost']:,}", f"{recap_pct}% recaptured nearby", "warn")
            with k3:
                render_kpi_card("Proposed Night CM", fmt_inr(sres["proposed_cm_total"]), f"₹{sres['proposed_cm_per_order']:+.2f}/order", "pos" if sres["proposed_cm_total"] >= 0 else "neg")
            with k4:
                render_kpi_card("Total CM Improvement", fmt_inr(sres["cm_delta"]), f"from {fmt_inr(sres['base_cm_total'])}", "pos" if sres["cm_delta"] >= 0 else "neg")
            st.plotly_chart(charts.chart_store_density_scatter(stores_df), width="stretch")
        return

    st.markdown("<div class='section-head'>Quick Strategy Presets</div>", unsafe_allow_html=True)
    p1, p2, p3, p4 = st.columns(4)
    if p1.button("Baseline (Current)", width="stretch"):
        st.session_state.update(dl_fee=11.6, dl_disc=0, dl_rider=0, dl_store=0, dl_aov=0, dl_vol=0, dl_ref=False)
    if p2.button("₹25 Fee + 10% AOV", width="stretch"):
        st.session_state.update(dl_fee=25.0, dl_disc=0, dl_rider=0, dl_store=0, dl_aov=10, dl_vol=-8, dl_ref=False)
    if p3.button("Consolidate 25% Stores", width="stretch"):
        st.session_state.update(dl_fee=25.0, dl_disc=-25, dl_rider=-10, dl_store=-25, dl_aov=10, dl_vol=-5, dl_ref=False)
    if p4.button("Turnaround Blueprint", width="stretch"):
        st.session_state.update(dl_fee=29.0, dl_disc=-50, dl_rider=-12, dl_store=-30, dl_aov=15, dl_vol=-6, dl_ref=True)

    # Defaults on first load (initialize before widgets without passing conflicting value args)
    defaults = {"dl_fee": 11.6, "dl_disc": 0, "dl_rider": 0, "dl_store": 0, "dl_aov": 0, "dl_vol": 0, "dl_ref": False}
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)

    ctrl_col, out_col = st.columns([1.0, 2.0])
    with ctrl_col:
        st.markdown("<div class='section-head'>Scenario Levers</div>", unsafe_allow_html=True)
        fee = st.slider("Avg Delivery Fee (₹ / order)", 0.0, 50.0, step=1.0, key="dl_fee")
        disc = st.slider("Discount Change (%)", -100, 100, step=5, key="dl_disc")
        rider = st.slider("Rider Cost Change (%)", -40, 40, step=2, key="dl_rider")
        store = st.slider("Night Store Cost Change (%)", -60, 40, step=5, key="dl_store")
        aov = st.slider("AOV Uplift (%)", -20, 40, step=1, key="dl_aov")
        vol = st.slider("Order Volume Elasticity (%)", -40, 60, step=1, key="dl_vol")
        ref_drag = st.toggle("Deduct Refund Drag (Sensitivity)", key="dl_ref")
        use_baseline_fee = st.checkbox("Use exact baseline avg delivery fee per city", value=False)

    sim = simulate_night_scenario(
        ScenarioInputs(
            city_filter=city_filter,
            delivery_fee_inr=None if use_baseline_fee else fee,
            discount_change_pct=float(disc),
            rider_cost_change_pct=float(rider),
            store_cost_change_pct=float(store),
            aov_uplift_pct=float(aov),
            order_volume_change_pct=float(vol),
            include_refund_drag=ref_drag,
        )
    )

    with out_col:
        b, pr, dl = sim["baseline"], sim["proposed"], sim["delta"]
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card("Baseline CM / Order", f"₹{b['cm_per_order']:+.2f}", fmt_inr(b["cm_total"]), "neg" if b["cm_per_order"] < 0 else "pos")
        with m2:
            render_kpi_card("Proposed CM / Order", f"₹{pr['cm_per_order']:+.2f}", fmt_inr(pr["cm_total"]), "pos" if pr["cm_per_order"] >= 0 else "neg")
        with m3:
            render_kpi_card("Total CM Impact", fmt_inr(dl["cm_total"]), f"₹{dl['cm_per_order']:+.2f} / order", "pos" if dl["cm_total"] >= 0 else "neg")
        with m4:
            be = pr["breakeven_orders_per_store_night"]
            be_str = f"{be:.1f}" if be is not None else "N/A"
            render_kpi_card("Breakeven / Store-Night", be_str, f"Current: {pr['current_orders_per_store_night']:.1f} orders", "warn")

        st.plotly_chart(charts.chart_scenario_comparison(sim["by_city"]), width="stretch")

    st.markdown("<div class='section-head'>City-by-City Simulation Breakdown</div>", unsafe_allow_html=True)
    bc = sim["by_city"][[
        "city", "base_orders", "proposed_orders", "proposed_var_cm_po",
        "base_cm_po", "proposed_cm_po", "cm_total_delta",
        "current_orders_per_store_night", "breakeven_orders_per_store_night", "profitable",
    ]].copy()
    bc.columns = [
        "City", "Base Orders", "Proposed Orders", "Var CM/Order (₹)",
        "Base CM/Order (₹)", "Proposed CM/Order (₹)", "Total CM Δ (₹)",
        "Orders/Store-Night", "Breakeven/Store-Night", "Profitable?",
    ]
    st.dataframe(
        bc.style.format({
            "Var CM/Order (₹)": "₹{:+.2f}",
            "Base CM/Order (₹)": "₹{:+.2f}",
            "Proposed CM/Order (₹)": "₹{:+.2f}",
            "Total CM Δ (₹)": "₹{:+,.0f}",
            "Orders/Store-Night": "{:.1f}",
            "Breakeven/Store-Night": "{:.1f}",
        }),
        hide_index=True,
        width="stretch",
    )

    with st.expander("Transparent Model Assumptions"):
        for a in sim["assumptions"]:
            st.markdown(f"- {a}")


# ---------------------------------------------------------------------------
# 6. ASK NIGHTOWL AI
# ---------------------------------------------------------------------------
def render_ask_ai(api_key: str, model_name: str) -> None:
    render_page_hero(
        "Generative AI Business Analyst",
        "Ask NightOwl AI",
        "Tool-calling OpenAI analyst backed exclusively by verified DuckDB calculations. Every number is computed in Python/SQL and backed by inspectable evidence.",
    )

    resolved_key, _, resolved_model, provider = _resolve_llm_config(api_key, model_name)
    if resolved_key:
        provider_title = "Groq" if provider == "groq" else "OpenAI"
        st.markdown(
            f"<span class='pill pill-green'>Live {provider_title} Tool-Calling ({resolved_model})</span>"
            "<span class='pill pill-orange'>12 Verified DuckDB Tools</span>"
            "<span class='pill'>Numeric Grounding Audit + Inline Charts</span>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            "<span class='pill pill-orange'>Verified Local DuckDB Router (Add OPENAI_API_KEY or GROQ_API_KEY for live LLM synthesis)</span>"
            "<span class='pill'>12 Verified DuckDB Tools</span>",
            unsafe_allow_html=True,
        )

    st.session_state.setdefault("chat_messages", [])
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)

    # Prompt starters
    starters = [
        "Which city has the most negative night CM and why?",
        "Should we roll out free night delivery? Check margin too.",
        "Why is night on-time % higher than day?",
        "Compare rider utilization across cities at night.",
        "How do NIGHT15 and SAVE15 promos impact margin?",
        "Simulate ₹25 delivery fee + 10% AOV uplift.",
    ]
    cols = st.columns(3)
    queued_prompt = None
    for i, sp in enumerate(starters):
        if cols[i % 3].button(sp, key=f"starter_{i}", width="stretch"):
            queued_prompt = sp

    # Clear chat button
    if st.session_state["chat_messages"] and st.button("Clear conversation", key="clear_chat"):
        st.session_state["chat_messages"] = []
        st.rerun()

    def _render_inline_chart(chart_id: str | None) -> None:
        if not chart_id:
            return
        if chart_id == "experiment":
            ex_c = _cached_experiment("All")
            st.plotly_chart(charts.chart_experiment_city_lift(ex_c["city_breakdown"]), width="stretch")
        elif chart_id == "promo":
            st.plotly_chart(charts.chart_promo_comparison(_cached_promos("All")), width="stretch")
        elif chart_id == "rider":
            st.plotly_chart(charts.chart_rider_utilization(_cached_riders("All")["by_city"]), width="stretch")
        elif chart_id == "refund":
            st.plotly_chart(charts.chart_refund_comparison(_cached_refunds("All")["naive_comparison"]), width="stretch")
        elif chart_id == "hourly":
            st.plotly_chart(charts.chart_hourly_orders(_cached_hourly("All", True)), width="stretch")
        elif chart_id == "weekly":
            st.plotly_chart(charts.chart_weekly_orders_trend(_cached_weekly("All")), width="stretch")
        elif chart_id == "city_cm":
            st.plotly_chart(charts.chart_night_cm_by_city(_cached_city_perf("Night", True)), width="stretch")
        elif chart_id == "sla":
            sm = _cached_summary("All", True)["by_period"]
            st.plotly_chart(charts.chart_sla_comparison(sm["Night"], sm["Day"]), width="stretch")

    def _render_meta_pills(meta: dict[str, Any]) -> None:
        pills = []
        if meta.get("latency_sec"):
            pills.append(f"<span class='pill'>⏱ {meta['latency_sec']:.2f}s</span>")
        g = meta.get("grounding") or {}
        if g.get("checked", 0) > 0:
            tone = "pill-green" if g.get("ratio", 0) >= 0.85 else "pill-orange"
            pills.append(f"<span class='pill {tone}'>✓ {g['label']}</span>")
        if pills:
            st.markdown("".join(pills), unsafe_allow_html=True)

    # Render history
    for idx, msg in enumerate(st.session_state["chat_messages"]):
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant" and msg.get("note"):
                st.warning(f"Fallback mode active: {msg['note']}")
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                _render_meta_pills(msg)
                _render_inline_chart(msg.get("inline_chart"))
            if msg["role"] == "assistant" and msg.get("tool_calls"):
                with st.expander(f"Inspect Verified Tool Evidence ({len(msg['tool_calls'])} tool call(s)) • {msg.get('mode', '')}"):
                    if msg.get("note"):
                        st.caption(msg["note"])
                    for tc in msg["tool_calls"]:
                        st.markdown(f"**Tool:** `{tc['tool']}`  |  **Args:** `{json.dumps(tc.get('arguments', {}))}`")
                        st.json(tc["data"], expanded=False)

    user_q = st.chat_input("Ask a business question about Zippto NightOwl...")
    prompt = queued_prompt or user_q

    if prompt:
        st.session_state["chat_messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Running verified DuckDB analytical tools..."):
                resp = ask_nightowl(
                    question=prompt,
                    chat_history=st.session_state["chat_messages"][:-1],
                    api_key=api_key,
                    model=model_name,
                )
            if resp.error:
                st.warning(f"Fallback mode active: {resp.error}")
            st.markdown(resp.answer)
            _render_meta_pills({"latency_sec": resp.latency_sec, "grounding": resp.grounding})
            _render_inline_chart(resp.inline_chart)
            if resp.tool_calls:
                with st.expander(f"Inspect Verified Tool Evidence ({len(resp.tool_calls)} tool call(s)) • {resp.mode}"):
                    if resp.error:
                        st.caption(resp.error)
                    for tc in resp.tool_calls:
                        st.markdown(f"**Tool:** `{tc['tool']}`  |  **Args:** `{json.dumps(tc.get('arguments', {}))}`")
                        st.json(tc["data"], expanded=False)

        st.session_state["chat_messages"].append({
            "role": "assistant",
            "content": resp.answer,
            "tool_calls": resp.tool_calls,
            "mode": resp.mode,
            "note": resp.error,
            "latency_sec": resp.latency_sec,
            "grounding": resp.grounding,
            "inline_chart": resp.inline_chart,
        })


# ---------------------------------------------------------------------------
# 7. DATA QUALITY & METHODOLOGY
# ---------------------------------------------------------------------------
def render_methodology() -> None:
    render_page_hero(
        "Audit Trail & Reproducibility",
        "Data Quality & Methodology",
        "Raw-to-clean pipeline audit, exact business definitions, all 12 mandatory answers with DuckDB SQL, and exportable evidence.",
    )

    dq = _cached_dq()
    answers = _cached_answers()

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Raw Order Rows", f"{dq['raw_row_count']:,}", f"6 raw CSV + 1 JSON", "neutral")
    with k2:
        render_kpi_card("UTC Raw Rows", f"{dq['utc_raw_row_count']:,}", "100% legacy_pos ('Z')", "accent")
    with k3:
        render_kpi_card("Duplicates Removed", f"{dq['duplicate_rows_removed']:,}", f"Cross-source: {dq['cross_source_duplicate_orders']:,}", "warn")
    with k4:
        render_kpi_card("Test Orders Removed", f"{dq['test_rows_removed_after_dedup']:,}", f"{dq['test_rows_in_raw']} raw rows", "warn")
    with k5:
        render_kpi_card("Clean Delivered (16w)", f"{dq['delivered_orders_all_16w']:,}", f"0 unmatched refunds", "pos")

    st.markdown("<div class='section-head'>Before & After Data Quality Audit (Single View)</div>", unsafe_allow_html=True)
    st.dataframe(_cached_dq_table(), hide_index=True, width="stretch")

    st.markdown("<div class='section-head'>All 12 Mandatory Business Questions (Verified Answers + SQL)</div>", unsafe_allow_html=True)
    ans_df = pd.DataFrame([
        {"#": a["id"], "Business Question": a["question"], "Verified Answer": a["answer"], "Notes": a["notes"]}
        for a in answers
    ])
    st.dataframe(ans_df, hide_index=True, width="stretch", height=460)

    col_dl1, col_dl2, _ = st.columns([1, 1, 2])
    col_dl1.download_button(
        "Download 12 Answers (JSON)",
        data=json.dumps(answers, indent=2, default=str),
        file_name="nightowl_12_mandatory_answers.json",
        mime="application/json",
        width="stretch",
    )
    col_dl2.download_button(
        "Download 12 Answers (CSV)",
        data=ans_df.to_csv(index=False),
        file_name="nightowl_12_mandatory_answers.csv",
        mime="text/csv",
        width="stretch",
    )

    with st.expander("View Exact DuckDB SQL Queries for All 12 Questions"):
        for a in answers:
            st.markdown(f"**Q{a['id']}. {a['question']}** → `{a['answer']}`")
            st.code(a["sql"], language="sql")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("<div class='section-head'>Exact Business Definitions</div>", unsafe_allow_html=True)
        render_callout(
            "Core Rules Implemented Across Pipeline & Engine",
            "• <b>Night</b>: 00:00 IST inclusive to 04:00 IST exclusive (hours 0, 1, 2, 3).<br>"
            "• <b>Day</b>: All other hours (04:00–23:59 IST).<br>"
            "• <b>Since Launch</b>: Orders placed ≥ 2026-09-28 00:00:00 IST (Week 9).<br>"
            "• <b>Refunds</b>: Negative `-R` rows linked to parent `order_id` (4,303 cross-period refunds accurately attributed).<br>"
            "• <b>Net Revenue</b>: `22% × (GMV − discount) + delivery_fee` (`cost_sheet.json`).<br>"
            "• <b>Night Store Cost</b>: `₹2,300 × 16 stores × 56 nights = ₹20,60,800` (complete spine incl. 0-order store-nights).<br>"
            "• <b>Experiment Denominator</b>: All 42,000 assigned users (including zero-order users).",
            "info",
        )
    with c2:
        st.markdown("<div class='section-head'>Raw City Spelling Audit (Normalized)</div>", unsafe_allow_html=True)
        city_audit = pd.DataFrame(
            [{"Raw City Spelling": k, "Raw Rows": v} for k, v in sorted(dq["raw_city_counts"].items(), key=lambda x: -x[1])]
        )
        st.dataframe(city_audit, hide_index=True, width="stretch", height=240)

    st.markdown("<div class='section-head'>Raw Source Schema Inventory</div>", unsafe_allow_html=True)
    st.dataframe(pd.DataFrame(dq["raw_schemas"]), hide_index=True, width="stretch")

    st.markdown("<div class='section-head'>Executive CFO Memo & AI Judgment Note</div>", unsafe_allow_html=True)
    doc_view = st.segmented_control(
        "Document View",
        options=["CFO Decision Memo", "AI Judgment Note"],
        default="CFO Decision Memo",
        label_visibility="collapsed",
    ) or "CFO Decision Memo"
    doc_path = config.DOCS_DIR / ("cfo_memo.md" if doc_view == "CFO Decision Memo" else "ai_judgment.md")
    if doc_path.exists():
        st.container(border=True).markdown(doc_path.read_text(encoding="utf-8"))
