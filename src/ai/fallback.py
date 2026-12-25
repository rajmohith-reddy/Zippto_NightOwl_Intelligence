"""Multi-intent verified DuckDB fallback analyst (used when LLM API is unavailable/unconfigured)."""

from __future__ import annotations

import json
import re
from typing import Any

from src.ai.tools import execute_tool
from src.analytics.queries import get_hourly_distribution, get_weekly_trends


def detect_cities(question: str) -> list[str]:
    """Extract all mentioned canonical cities in order of appearance."""
    q = question.lower()
    patterns = [
        ("Bengaluru", r"\b(bengaluru|bangalore|blr)\b"),
        ("Mumbai", r"\b(mumbai|bombay)\b"),
        ("Gurugram", r"\b(gurugram|gurgaon)\b"),
        ("Hyderabad", r"\b(hyderabad|hyd)\b"),
    ]
    found: list[tuple[int, str]] = []
    for city, pat in patterns:
        m = re.search(pat, q)
        if m:
            found.append((m.start(), city))
    found.sort(key=lambda x: x[0])
    return [c for _, c in found]


def _extract_scenario_args(question: str, city: str) -> dict[str, Any]:
    q = question.lower()
    args: dict[str, Any] = {"city_filter": city}

    m_fee = re.search(r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d+)?)\s*(?:delivery\s*)?fee", q) or re.search(
        r"(?:delivery\s*)?fee\s*(?:of|to|at|=)?\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)", q
    )
    args["delivery_fee_inr"] = float(m_fee.group(1)) if m_fee else 25.0

    def _pct_for(keyword_pat: str) -> float | None:
        m = re.search(rf"([+-]?\d+(?:\.\d+)?)\s*%\s*(?:[a-z]+\s+){{0,2}}{keyword_pat}", q)
        if m:
            return float(m.group(1))
        m2 = re.search(rf"{keyword_pat}\s*(?:by|of|change|cut|down|up|uplift)?\s*([+-]?\d+(?:\.\d+)?)\s*%", q)
        if m2:
            val = float(m2.group(1))
            if re.search(r"\b(cut|reduce|lower|drop|decrease|down)\b", q[max(0, m2.start() - 18):m2.end()]):
                return -abs(val)
            return val
        return None

    for key, pat in [
        ("aov_uplift_pct", r"aov|basket"),
        ("discount_change_pct", r"discount"),
        ("rider_cost_change_pct", r"rider"),
        ("store_cost_change_pct", r"store"),
        ("order_volume_change_pct", r"volume|order"),
    ]:
        val = _pct_for(pat)
        if val is not None:
            args[key] = val
    if "refund" in q:
        args["include_refund_drag"] = True
    return args


def run_local_fallback(question: str) -> tuple[str, list[dict[str, Any]]]:
    """Return (markdown_answer, tool_calls) using verified DuckDB tools."""
    q = question.lower().strip()
    cities = detect_cities(question)
    city = cities[0] if cities else "All"
    calls: list[dict[str, Any]] = []

    m_q = re.search(r"\b(?:q|question)\s*#?\s*(1[0-2]|[1-9])\b", q)
    if m_q:
        res = execute_tool("get_mandatory_answers", {"question_id": int(m_q.group(1))})
        calls.append(res)
        a = res["data"][0]
        return (
            f"**Verified Result**\n**Q{a['id']} — {a['question']}:** {a['answer']}\n\n"
            f"**Supporting Evidence**\n- {a['notes']}\n\n"
            f"**Interpretation**\nFollows exact Zippto NightOwl business definitions (IST, delivered orders, parent `order_id` refund linkage, all 42,000 assigned users for Q12).\n\n"
            f"**Recommended Action**\nCross-check this KPI in **Overview** or **Data Quality & Methodology**.\n\n"
            f"**Data Limitations**\n- Applies to Zippto Night Owl v1.1 (Aug 3 – Nov 22, 2026 IST).",
            calls,
        )

    if len(cities) >= 2:
        period = "Night" if "night" in q else ("Day" if "day" in q else "All")
        res = execute_tool("get_city_performance", {"period": period, "since_launch_only": True})
        calls.append(res)
        rows = {r["city"]: r for r in res["data"]}
        sel = [rows[c] for c in cities if c in rows]
        leader = max(sel, key=lambda r: r["net_gmv"])
        better_cm = max(sel, key=lambda r: r["cm_per_order"])
        lines = "\n".join(
            f"- **{r['city']}** ({period}): {r['orders']:,} orders | Net GMV ₹{r['net_gmv']:,.0f} (rank #{r['net_gmv_rank']}) | "
            f"AOV ₹{r['aov']:,.2f} | On-Time {r['on_time_pct']:.2f}% | Refund {r['refund_rate_pct']:.2f}% | "
            f"CM/Order **₹{r['cm_per_order']:+.2f}** (avg {r['avg_orders_per_store_night']:.1f} night orders/store-night)"
            for r in sel
        )
        return (
            f"**Verified Result**\nComparing **{' vs '.join(cities)}** ({period}): **{leader['city']}** leads Net GMV "
            f"(₹{leader['net_gmv']:,.0f}), while **{better_cm['city']}** has better unit economics (**₹{better_cm['cm_per_order']:+.2f}/order**).\n\n"
            f"**Supporting Evidence**\n{lines}\n\n"
            f"**Interpretation**\nNight CM differences stem mainly from order density over fixed ₹2,300/store-night cost.\n\n"
            f"**Recommended Action**\nFocus growth in **{better_cm['city']}** and evaluate store consolidation in lower-density cities.\n\n"
            f"**Data Limitations**\n- First 8 post-launch weeks (28 Sep – 22 Nov 2026 IST).",
            calls,
        )

    if any(k in q for k in ("simulate", "scenario", "breakeven", "break-even", "what if", "turnaround")) or (
        "fee" in q and any(k in q for k in ("%", "uplift", "cut", "reduce", "raise", "increase", "change"))
    ):
        sim_args = _extract_scenario_args(question, city)
        res = execute_tool("run_scenario_simulation", sim_args)
        calls.append(res)
        d = res["data"]
        return (
            f"**Verified Result**\nScenario ({city}, levers `{json.dumps({k: v for k, v in sim_args.items() if k != 'city_filter'})}`): "
            f"Night CM moves **₹{d['baseline']['cm_per_order']:+.2f} → ₹{d['proposed']['cm_per_order']:+.2f}/order** "
            f"(total Δ **₹{d['delta']['cm_total']:+,.0f}**).\n\n"
            f"**Supporting Evidence**\n- Weighted variable CM/order: ₹{d['proposed']['weighted_var_cm_per_order']:.2f}.\n"
            f"- Breakeven: **{d['proposed']['breakeven_orders_per_store_night']}** orders/store-night vs current **{d['proposed']['current_orders_per_store_night']}**.\n\n"
            f"**Interpretation**\nHigher realized delivery fees, lower discounts, or fewer night stores sharply narrow fixed-cost drag.\n\n"
            f"**Recommended Action**\nFine-tune MOV thresholds and store closures inside **Decision Lab**.\n\n"
            f"**Data Limitations**\n- Volume elasticity follows the explicit input parameter.",
            calls,
        )

    if any(k in q for k in ("promo", "night15", "save15", "coupon")):
        res = execute_tool("get_promo_performance", {"city": city})
        calls.append(res)
        lines = "\n".join(
            f"- **{r['period']} / {r['promo_code']}**: {r['orders']:,} orders ({r['order_share_pct']:.1f}%) | "
            f"AOV ₹{r['aov']:,.2f} | Avg Discount ₹{r['avg_discount']:.2f} | Var CM/order **₹{r['avg_variable_cm']:+.2f}**"
            for r in res["data"]
        )
        return (
            f"**Verified Result**\nPromo codes (`NIGHT15`, `SAVE15`) deliver **no AOV lift** while cutting variable CM/order by **~₹14**.\n\n"
            f"**Supporting Evidence**\n{lines}\n\n"
            f"**Interpretation**\nFlat percentage promos subsidize existing baskets without expanding ticket size.\n\n"
            f"**Recommended Action**\nReplace blanket promos with MOV-gated offers (e.g., ₹599+ free delivery or bundles).\n\n"
            f"**Data Limitations**\n- No randomized holdout exists specifically for promo codes.",
            calls,
        )

    if any(k in q for k in ("rider", "workload", "fleet", "utilization")):
        res = execute_tool("get_rider_utilization", {"city": city})
        calls.append(res)
        d = res["data"]
        lines = "\n".join(
            f"- **{r['city']}**: {r['active_riders']} riders | **{r['orders_per_rider']:.1f} night orders/rider** | "
            f"avg {r['avg_delivered_min']:.2f}m | on-time {r['on_time_pct']:.1f}%"
            for r in d["by_city"]
        )
        return (
            f"**Verified Result**\nRider workload varies **{d['workload_ratio_max_min']:.2f}×** across cities despite identical 60-rider rosters.\n\n"
            f"**Supporting Evidence**\n{lines}\n\n"
            f"**Interpretation**\nHyderabad and Gurugram riders handle roughly half the night orders of Bengaluru riders.\n\n"
            f"**Recommended Action**\nRight-size night rider shifts in lower-volume cities to match hourly demand curves.\n\n"
            f"**Data Limitations**\n- Active shift hours and idle wait times are not logged in raw data.",
            calls,
        )

    if any(k in q for k in ("experiment", "free delivery", "free-delivery", "a/b", "control", "treatment", "srm", "novelty")) or re.search(r"\blift\b", q):
        res = execute_tool("get_experiment_results", {"city": city})
        calls.append(res)
        d = res["data"]
        p, cm, act, srm = d["primary_orders_per_user"], d["variable_cm_per_user"], d["activation_rate"], d["srm_check"]
        p_str = "< 1e-10" if p["p_value"] < 1e-10 else f"= {p['p_value']:.2e}"
        w78_line = ""
        if "late_period_w78" in d:
            lw = d["late_period_w78"]
            w78_line = f"- **Novelty decay (W7–W8 pooled):** {lw['lift_pct']:+.2f}% (95% CI [{lw['ci_95_lift_low_pct']:+.2f}%, {lw['ci_95_lift_high_pct']:+.2f}%], p = {lw['p_value']:.4f}) — indistinguishable from zero!\n"
        return (
            f"**Verified Result**\nFree delivery ({d['filter_city']}, {d['total_assigned_users']:,} users) shows a headline **+{p['lift_pct']:.2f}%** 8-week average lift "
            f"(**{p['mean_control']:.4f} → {p['mean_treatment']:.4f}**, t = {p['t_stat']:.2f}, p {p_str}), **but the lift had disappeared by Week 8 (novelty effect).**\n\n"
            f"**Supporting Evidence**\n"
            f"{w78_line}"
            f"- 8w Welch 95% CI: [{p['ci_95_lift_low_pct']:+.2f}%, {p['ci_95_lift_high_pct']:+.2f}%].\n"
            f"- Conversion (any night order): {act['mean_treatment']*100:.2f}% vs {act['mean_control']*100:.2f}%.\n"
            f"- **Variable CM/assigned user**: ₹{cm['mean_control']:.2f} → ₹{cm['mean_treatment']:.2f} (**₹{cm['abs_diff']:+.2f}/user**).\n"
            f"- SRM check: {srm['n_treatment']:,} vs {srm['n_control']:,} (p = {srm['p_value']:.4f}).\n\n"
            f"**Interpretation**\nThe headline +14.85% lift is inflated by early novelty (+36.6% W1 → 0.0% W8) while waiving ₹25 destroys margin immediately.\n\n"
            f"**Recommended Action**\n**End unconditional free night delivery**, consolidate Gurugram & Hyderabad night stores, and monitor Bengaluru/Mumbai on a ₹599 MOV threshold.\n\n"
            f"**Data Limitations**\n- {d['limitations'][0]}",
            calls,
        )

    if any(k in q for k in ("on-time", "on time", "sla", "promised", "late", "delivery time", "minutes", "speed", "fast", "slow")):
        res = execute_tool("get_night_day_comparison", {"city": city})
        calls.append(res)
        n, dy = res["data"]["night"], res["data"]["day"]
        return (
            f"**Verified Result**\nOn-time % ({city}): **Night {n['on_time_pct']:.2f}%** vs **Day {dy['on_time_pct']:.2f}%** — "
            f"yet Night is **slower** (**{n['avg_delivered_min']:.2f}m** vs **{dy['avg_delivered_min']:.2f}m**).\n\n"
            f"**Supporting Evidence**\n- Night SLA: **{n['avg_promised_min']:.0f} min** promised vs {n['avg_delivered_min']:.2f}m actual.\n"
            f"- Day SLA: **{dy['avg_promised_min']:.0f} min** promised vs {dy['avg_delivered_min']:.2f}m actual.\n\n"
            f"**Interpretation**\nHigher night on-time % is an **SLA-promise artifact** (50% looser promise at night).\n\n"
            f"**Recommended Action**\nTrack actual delivery P50/P90 minutes alongside SLA compliance.\n\n"
            f"**Data Limitations**\n- Raw data does not separate picking time from travel time.",
            calls,
        )

    if any(k in q for k in ("refund", "return", "reconcil")):
        res = execute_tool("get_refund_analysis", {"city": city})
        calls.append(res)
        bp = {r["period"]: r for r in res["data"]["by_period"]}
        nc = {r["period"]: r for r in res["data"]["naive_comparison"]}
        return (
            f"**Verified Result**\nRefund rate ({city}): **Night {bp['Night']['refund_gmv_rate_pct']:.2f}%** vs **Day {bp['Day']['refund_gmv_rate_pct']:.2f}%**.\n\n"
            f"**Supporting Evidence**\n- Night refunded GMV: ₹{bp['Night']['refunded_gmv']:,.2f} ({int(bp['Night']['refunded_orders']):,} orders).\n"
            f"- Naive refund timestamp trap would misreport **{nc['Night']['naive_refund_rate_pct']:.2f}% Night** vs **{nc['Day']['naive_refund_rate_pct']:.2f}% Day**.\n\n"
            f"**Interpretation**\nNight orders suffer ~{bp['Night']['refund_gmv_rate_pct']/bp['Day']['refund_gmv_rate_pct']:.2f}× higher refund rate.\n\n"
            f"**Recommended Action**\nAudit late-night picking QA and cold-chain packing.\n\n"
            f"**Data Limitations**\n- Refund reason codes are absent from the dataset.",
            calls,
        )

    if any(k in q for k in ("aov", "basket", "order value", "ticket", "discount")):
        res = execute_tool("get_night_day_comparison", {"city": city})
        calls.append(res)
        n, dy = res["data"]["night"], res["data"]["day"]
        return (
            f"**Verified Result**\nAOV ({city}): **Night ₹{n['aov']:,.2f}** vs **Day ₹{dy['aov']:,.2f}** (**₹{n['aov']-dy['aov']:+.2f}**).\n\n"
            f"**Supporting Evidence**\n- Avg discount: Night ₹{n['avg_discount']:.2f} vs Day ₹{dy['avg_discount']:.2f}.\n"
            f"- Avg delivery fee: Night ₹{n['avg_delivery_fee']:.2f} vs Day ₹{dy['avg_delivery_fee']:.2f}.\n\n"
            f"**Interpretation**\nSmaller night baskets reduce gross margin by ₹22 per ₹100 AOV drop.\n\n"
            f"**Recommended Action**\nPromote night bundles and MOV thresholds above ₹550–₹600.\n\n"
            f"**Data Limitations**\n- SKU-level contents are unavailable.",
            calls,
        )

    if any(k in q for k in ("hour", "peak", "busy", "midnight", "1 am", "2 am", "3 am")):
        hdf = get_hourly_distribution(city=city, since_launch_only=True)
        night_h = hdf.loc[hdf["period"] == "Night"].sort_values("hour")
        peak_n = night_h.sort_values("orders", ascending=False).iloc[0]
        calls.append({
            "tool": "get_hourly_distribution",
            "arguments": {"city": city, "since_launch_only": True},
            "data": night_h[["hour", "orders", "aov", "rider_cost_per_order", "on_time_pct"]].round(2).to_dict(orient="records"),
        })
        lines = "\n".join(f"- **{int(r['hour']):02d}:00 IST**: {int(r['orders']):,} orders | AOV ₹{r['aov']:,.2f}" for _, r in night_h.iterrows())
        return (
            f"**Verified Result**\nPeak night hour ({city}): **{int(peak_n['hour']):02d}:00 IST** ({int(peak_n['orders']):,} orders).\n\n"
            f"**Supporting Evidence**\n{lines}\n\n"
            f"**Interpretation**\nFlat ₹58 rider cost applies across all four night hours regardless of volume.\n\n"
            f"**Recommended Action**\nAlign staffing cutoffs closely to the hourly demand curve.\n\n"
            f"**Data Limitations**\n- Rider costs are hourly buckets without intra-hour surge.",
            calls,
        )

    if any(k in q for k in ("trend", "week", "growth", "trajectory")):
        wdf = get_weekly_trends(city=city)
        nw = wdf.loc[wdf["period"] == "Night"].sort_values("week_num")
        fw, lw = nw.iloc[0], nw.iloc[-1]
        chg = (lw["orders"] - fw["orders"]) / fw["orders"] * 100.0 if fw["orders"] else 0.0
        calls.append({
            "tool": "get_weekly_trends",
            "arguments": {"city": city},
            "data": nw[["week_num", "orders", "net_gmv", "cm_per_order"]].round(2).to_dict(orient="records"),
        })
        return (
            f"**Verified Result**\nNight orders ({city}): **{int(fw['orders']):,} (W{int(fw['week_num'])}) → {int(lw['orders']):,} (W{int(lw['week_num'])})** ({chg:+.1f}%).\n\n"
            f"**Supporting Evidence**\n- W{int(fw['week_num'])}: CM/order ₹{fw['cm_per_order']:+.2f} | W{int(lw['week_num'])}: CM/order ₹{lw['cm_per_order']:+.2f}.\n\n"
            f"**Interpretation**\nTrack volume alongside store-night CM to ensure scale improves profitability.\n\n"
            f"**Recommended Action**\nReview weekly cohorts in **Customer Intelligence**.\n\n"
            f"**Data Limitations**\n- Only 8 post-launch weeks available.",
            calls,
        )

    if any(k in q for k in ("repeat", "customer", "retention", "segment", "cohort", "loyalty")):
        res = execute_tool("get_customer_repeat_metrics", {"city": city})
        calls.append(res)
        d = res["data"]
        top_seg = max(d["segments"], key=lambda s: s["gmv_share_pct"])
        return (
            f"**Verified Result**\nNight repeat rate ({city}): **{d['night_repeat_rate_pct']:.2f}%** ({d['repeat_night_customers']:,} / {d['total_night_customers']:,}).\n\n"
            f"**Supporting Evidence**\n- Top GMV segment: **{top_seg['segment']}** ({top_seg['gmv_share_pct']:.1f}% of night GMV).\n\n"
            f"**Interpretation**\nRetention is already strong; profitability depends on basket economics and store density.\n\n"
            f"**Recommended Action**\nTarget Regular & Power Owl cohorts with MOV perks.\n\n"
            f"**Data Limitations**\n- First 8 post-launch weeks only.",
            calls,
        )

    if any(k in q for k in ("data quality", "clean", "duplicate", "utc", "test order", "pipeline", "raw")):
        res = execute_tool("get_data_quality_summary")
        calls.append(res)
        d = res["data"]
        return (
            f"**Verified Result**\nCleaned **{d['raw_row_count']:,}** raw rows → **{d['delivered_orders_all_16w']:,}** delivered orders.\n\n"
            f"**Supporting Evidence**\n- UTC rows: **{d['utc_raw_row_count']:,}** | Dups removed: **{d['duplicate_rows_removed']:,}** | Test removed: **{d['test_rows_removed_after_dedup']:,}** | City fixes: **{d['city_spelling_fixes']:,}**.\n\n"
            f"**Interpretation**\nData cleaning prevents severe distortion of night share, GMV, and refund rates.\n\n"
            f"**Recommended Action**\nStandardize UTC timestamps and city IDs upstream.\n\n"
            f"**Data Limitations**\n- Deduplication prefers `app` IST rows when both systems share an `order_id`.",
            calls,
        )

    if any(k in q for k in ("city", "hyderabad", "gurugram", "bengaluru", "mumbai", "profit", "margin", "loss", "worst", "rank", "store", "cost")):
        res_cm = execute_tool("get_contribution_margin_breakdown", {"city": city})
        calls.append(res_cm)
        cn = sorted(res_cm["data"]["city_night"], key=lambda r: r["cm_per_order"])
        worst = cn[0]
        lines = "\n".join(
            f"- **{r['city']}**: {r['orders']:,} orders | {r['avg_orders_per_store_night']:.1f}/store-night | CM/order **₹{r['cm_per_order']:+.2f}**"
            for r in cn
        )
        return (
            f"**Verified Result**\nMost negative city ({city}): **{worst['city']}** at **₹{worst['cm_per_order']:+.2f}/night order**.\n\n"
            f"**Supporting Evidence**\n{lines}\n\n"
            f"**Interpretation**\nVariable margin before fixed store cost is positive (~₹49/order); losses come from fixed-cost density.\n\n"
            f"**Recommended Action**\nTest closing the lowest-density stores in Hyderabad & Gurugram via **Decision Lab**.\n\n"
            f"**Data Limitations**\n- Official formula uses gross GMV (`cost_sheet.json`).",
            calls,
        )

    if any(k in q for k in ("overview", "summary", "kpi", "executive", "performance", "overall", "orders", "gmv", "hi", "hello", "help")):
        res_sum = execute_tool("get_overall_business_metrics", {"city": city, "since_launch_only": True})
        res_nd = execute_tool("get_night_day_comparison", {"city": city})
        calls.extend([res_sum, res_nd])
        s, n, dy = res_sum["data"], res_nd["data"]["night"], res_nd["data"]["day"]
        return (
            f"**Verified Result**\nSince launch ({s['filter_city']}): **{s['orders']:,}** delivered orders, **₹{s['net_gmv']:,.2f}** net GMV, **{s['night_share_pct']:.2f}%** night share.\n\n"
            f"**Supporting Evidence**\n- Night CM/order: **₹{n['cm_per_order']:+.2f}** vs Day: **₹{dy['cm_per_order']:+.2f}**.\n- On-time: Night {n['on_time_pct']:.2f}% vs Day {dy['on_time_pct']:.2f}%.\n\n"
            f"**Interpretation**\nStrong night adoption, negative margin due to rider + fixed store cost.\n\n"
            f"**Recommended Action**\nTry asking about **rider utilization**, **promo codes (`NIGHT15`)**, **MOV simulation**, **city comparisons**, or **Q1–Q12**.\n\n"
            f"**Data Limitations**\n- 8 post-launch weeks for night operations.",
            calls,
        )

    return (
        f"I didn't match *\"{question}\"* in local DuckDB mode. Try asking about **city comparisons**, **SLA paradox**, "
        f"**free-delivery experiment**, **rider utilization**, **promo codes (`NIGHT15`)**, **peak hours**, **weekly trends**, **MOV simulation**, or **Q1–Q12**.",
        calls,
    )
