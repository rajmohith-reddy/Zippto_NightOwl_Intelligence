"""Main dashboard: all four filters apply to all six KPIs, with drill-down.

Margin uses the per-order `contribution_margin` column, which already includes each
night order's share of its store-night cost. This reconciles with Q6 because the data
has no zero-order store-nights.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics.queries import get_connection

BAND_HOURS = {
    "00–03 Night": (0, 3),
    "06–11 Morning": (6, 11),
    "12–17 Afternoon": (12, 17),
    "18–21 Evening": (18, 21),
    "22–23 Late Eve": (22, 23),
}

METRICS = """
    COUNT(*) AS orders,
    SUM(gmv) AS gmv,
    AVG(gmv) AS aov,
    AVG(contribution_margin) AS margin_per_order,
    AVG(CASE WHEN on_time THEN 100.0 ELSE 0 END) AS on_time_pct
"""


def build_where(city: str, band: str, weeks: tuple[int, int], group: str) -> tuple[str, list]:
    clauses, params = ["week_num BETWEEN ? AND ?"], [int(weeks[0]), int(weeks[1])]
    if city != "All":
        clauses.append("city_clean = ?")
        params.append(city)
    if band != "All":
        clauses.append("hour_ist BETWEEN ? AND ?")
        params.extend(BAND_HOURS[band])
    if group != "All":
        clauses.append("experiment_group = ?")
        params.append(group)
    return " AND ".join(clauses), params


def slice_metrics(con, where: str, params: list, by: str | None = None) -> pd.DataFrame:
    """Six KPIs for a slice, optionally broken down by one column."""
    key = f"{by} AS key," if by else "'All' AS key,"
    return con.execute(
        f"""
        WITH f AS (SELECT * FROM delivered_orders WHERE {where}),
        rep AS (
            SELECT key, 100.0 * AVG(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_rate_pct
            FROM (SELECT {key} customer_id, COUNT(*) AS n FROM f GROUP BY 1, 2)
            GROUP BY 1
        ),
        m AS (SELECT {key} {METRICS} FROM f GROUP BY 1)
        SELECT m.*, rep.repeat_rate_pct FROM m JOIN rep USING (key) ORDER BY key
        """,
        params,
    ).fetchdf()


def _show(df: pd.DataFrame, label: str) -> None:
    st.dataframe(
        df.rename(columns={"key": label}).round(2), hide_index=True, width="stretch"
    )


def render_dashboard(city: str, band: str, weeks: tuple[int, int], group: str) -> None:
    st.title("NightOwl Dashboard")
    st.caption(
        f"City: {city} · Hour band: {band} · Weeks: W{weeks[0]}–W{weeks[1]} · Group: {group}. "
        "Change these in the sidebar. W9 is launch week. Repeat rate = share of customers "
        "in the current slice with 2 or more orders in it."
    )
    where, params = build_where(city, band, weeks, group)
    with get_connection() as con:
        total = slice_metrics(con, where, params)
        if total.empty:
            st.info("No delivered orders match these filters (night delivery starts in W9).")
            return
        t = total.iloc[0]
        cards = st.columns(6)
        for col, (name, value) in zip(cards, [
            ("Orders", f"{int(t.orders):,}"),
            ("GMV", f"₹{t.gmv / 1e5:,.1f} L"),
            ("AOV", f"₹{t.aov:,.2f}"),
            ("Margin / order", f"₹{t.margin_per_order:,.2f}"),
            ("Repeat rate", f"{t.repeat_rate_pct:.2f}%"),
            ("On-time", f"{t.on_time_pct:.2f}%"),
        ]):
            col.metric(name, value)

        st.subheader("Weekly trend")
        weekly = slice_metrics(con, where, params, "week_num").set_index("key")
        left, right = st.columns(2)
        left.caption("Orders by week")
        left.bar_chart(weekly["orders"])
        right.caption("Margin per order (₹) by week")
        right.line_chart(weekly["margin_per_order"])

        st.subheader("Drill-down: city → store → day → orders")
        _show(slice_metrics(con, where, params, "city_clean"), "City")

        cities = slice_metrics(con, where, params, "city_clean")["key"].tolist()
        pick_city = st.selectbox("Drill into city", cities)
        where += " AND city_clean = ?"
        params.append(pick_city)
        stores = slice_metrics(con, where, params, "store_id")
        _show(stores, "Store")

        pick_store = st.selectbox("Drill into store", stores["key"].tolist())
        where += " AND store_id = ?"
        params.append(pick_store)
        days = slice_metrics(con, where, params, "date_ist")
        _show(days, "Date")

        pick_day = st.selectbox("Drill into date", days["key"].tolist()[::-1],
                                format_func=lambda d: f"{d:%d %b %Y}")
        orders = con.execute(
            f"""SELECT order_id, created_at_ist, customer_id, experiment_group, gmv, discount,
                       delivery_fee, promised_minutes, delivered_minutes, on_time,
                       contribution_margin
                FROM delivered_orders WHERE {where} AND date_ist = ?
                ORDER BY created_at_ist""",
            params + [pick_day.date() if hasattr(pick_day, "date") else pick_day],
        ).fetchdf()
        st.dataframe(orders.round(2), hide_index=True, width="stretch")
