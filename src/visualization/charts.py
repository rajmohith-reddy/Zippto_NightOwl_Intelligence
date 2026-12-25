"""Reusable dark-mode Plotly visualizations (midnight navy + subtle orange)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src import config

T = config.THEME


def _base_layout(fig: go.Figure, title: str = "", height: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=T["text_primary"]), x=0.01, y=0.96) if title else None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,24,39,0.55)",
        font=dict(family="Inter, Segoe UI, system-ui, sans-serif", color=T["text_secondary"], size=12),
        height=height,
        margin=dict(l=48, r=24, t=52 if title else 24, b=44),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            borderwidth=0,
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(color=T["text_secondary"], size=11),
        ),
        hoverlabel=dict(bgcolor="#0F172A", bordercolor=T["border"], font=dict(color=T["text_primary"], size=12)),
        xaxis=dict(gridcolor="rgba(36,50,77,0.45)", zerolinecolor=T["border"], linecolor=T["border"]),
        yaxis=dict(gridcolor="rgba(36,50,77,0.45)", zerolinecolor=T["border"], linecolor=T["border"]),
    )
    return fig


def chart_weekly_orders_trend(weekly_df: pd.DataFrame) -> go.Figure:
    """Stacked bar of weekly Day vs Night orders across all 16 weeks with launch marker."""
    fig = go.Figure()
    for period, color in [("Day", T["day_color"]), ("Night", T["night_color"])]:
        sub = weekly_df.loc[weekly_df["period"] == period].sort_values("week_num")
        fig.add_trace(go.Bar(
            x=sub["week_num"],
            y=sub["orders"],
            name=period,
            marker_color=color,
            marker_line_width=0,
            hovertemplate=f"<b>Week %{{x}} ({period})</b><br>Orders: %{{y:,.0f}}<extra></extra>",
        ))
    fig.add_vline(
        x=8.5, line_width=1.5, line_dash="dash", line_color=T["accent_amber"],
        annotation_text="Night Launch (W9)", annotation_position="top right",
        annotation_font=dict(color=T["accent_amber"], size=11),
    )
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title_text="Week Number (Aug 3 – Nov 22, 2026)", dtick=1)
    fig.update_yaxes(title_text="Delivered Orders")
    return _base_layout(fig, "Weekly Delivered Orders: Day vs Night (16 Weeks)", height=360)


def chart_hourly_orders(hourly_df: pd.DataFrame) -> go.Figure:
    """24-hour IST order volume colored by Night (00–03) vs Day."""
    df = hourly_df.sort_values("hour")
    colors = [T["night_color"] if p == "Night" else T["day_color"] for p in df["period"]]
    fig = go.Figure(go.Bar(
        x=df["hour"],
        y=df["orders"],
        marker_color=colors,
        marker_line_width=0,
        customdata=df[["period", "rider_cost_per_order", "on_time_pct", "avg_delivered_min"]],
        hovertemplate=(
            "<b>%{x:02d}:00 IST (%{customdata[0]})</b><br>"
            "Orders: %{y:,.0f}<br>"
            "Rider Cost: ₹%{customdata[1]:.0f}/order<br>"
            "On-Time: %{customdata[2]:.1f}%<br>"
            "Avg Delivery: %{customdata[3]:.1f} min<extra></extra>"
        ),
    ))
    fig.add_vrect(
        x0=-0.5, x1=3.5, fillcolor="rgba(249,115,22,0.08)",
        line_width=1, line_dash="dot", line_color="rgba(249,115,22,0.45)",
        annotation_text="Night Window (00:00–03:59)", annotation_position="top left",
        annotation_font=dict(color=T["night_color"], size=11),
    )
    fig.update_xaxes(title_text="Hour of Day (IST)", dtick=1)
    fig.update_yaxes(title_text="Delivered Orders")
    return _base_layout(fig, "Hourly Order Distribution (IST)", height=350)


def chart_city_net_gmv(city_df: pd.DataFrame) -> go.Figure:
    """Horizontal ranked bar chart of Net GMV by city."""
    df = city_df.sort_values("net_gmv", ascending=True)
    colors = [config.CITY_COLORS.get(c, T["accent_blue"]) for c in df["city"]]
    fig = go.Figure(go.Bar(
        x=df["net_gmv"] / 1e6,
        y=df["city"],
        orientation="h",
        marker_color=colors,
        marker_line_width=0,
        text=[f"₹{v/1e6:.2f}M" for v in df["net_gmv"]],
        textposition="outside",
        textfont=dict(color=T["text_primary"], size=12),
        hovertemplate="<b>%{y}</b><br>Net GMV: ₹%{customdata[0]:,.0f}<br>Orders: %{customdata[1]:,.0f}<extra></extra>",
        customdata=df[["net_gmv", "orders"]],
    ))
    fig.update_xaxes(title_text="Net GMV (₹ Millions)", range=[0, df["net_gmv"].max() / 1e6 * 1.22])
    fig.update_yaxes(title_text="")
    return _base_layout(fig, "Net GMV by City Since Launch", height=320)


def chart_night_cm_by_city(city_night_df: pd.DataFrame) -> go.Figure:
    """Contribution margin per night order by city."""
    df = city_night_df.sort_values("cm_per_order", ascending=True)
    colors = [T["positive"] if v >= 0 else T["negative"] for v in df["cm_per_order"]]
    fig = go.Figure(go.Bar(
        x=df["cm_per_order"],
        y=df["city"],
        orientation="h",
        marker_color=colors,
        marker_line_width=0,
        text=[f"₹{v:+.2f}" for v in df["cm_per_order"]],
        textposition="outside",
        textfont=dict(color=T["text_primary"], size=12),
        customdata=df[["cm_total", "avg_orders_per_store_night", "store_cost_per_order"]],
        hovertemplate=(
            "<b>%{y} (Night)</b><br>"
            "CM/Order: ₹%{x:+.2f}<br>"
            "Total CM: ₹%{customdata[0]:,.0f}<br>"
            "Orders/Store-Night: %{customdata[1]:.1f}<br>"
            "Store Cost/Order: ₹%{customdata[2]:.2f}<extra></extra>"
        ),
    ))
    fig.add_vline(x=0, line_color=T["text_muted"], line_width=1.2)
    min_x = min(df["cm_per_order"].min(), -10) * 1.28
    max_x = max(df["cm_per_order"].max(), 5) * 1.28
    fig.update_xaxes(title_text="Contribution Margin per Night Order (₹)", range=[min_x, max_x])
    fig.update_yaxes(title_text="")
    return _base_layout(fig, "Night Contribution Margin / Order by City", height=320)


def chart_unit_economics_waterfall(period_metrics: dict, title: str = "Night Unit Economics Bridge (₹ / Order)") -> go.Figure:
    """Waterfall chart from 22% goods margin + delivery fee down to CM/order."""
    orders = period_metrics["orders"]
    goods_margin = (period_metrics["net_revenue"] - period_metrics["delivery_fees"]) / orders
    dfee = period_metrics["avg_delivery_fee"]
    rider = -period_metrics["avg_rider_cost"]
    pkg = -(period_metrics["packaging_cost"] / orders)
    store = -period_metrics["avg_store_cost_per_order"]
    cm = period_metrics["cm_per_order"]

    fig = go.Figure(go.Waterfall(
        orientation="v",
        measure=["relative", "relative", "relative", "relative", "relative", "total"],
        x=["22% Goods Margin", "Delivery Fee", "Rider Cost", "Packaging", "Store-Night Fixed", "CM / Order"],
        y=[goods_margin, dfee, rider, pkg, store, cm],
        text=[f"₹{v:+.1f}" for v in [goods_margin, dfee, rider, pkg, store]] + [f"₹{cm:+.2f}"],
        textposition="outside",
        textfont=dict(color=T["text_primary"], size=11),
        increasing=dict(marker=dict(color=T["positive"])),
        decreasing=dict(marker=dict(color=T["negative"])),
        totals=dict(marker=dict(color=T["accent_orange"] if cm < 0 else T["accent_blue"])),
        connector=dict(line=dict(color=T["border"], width=1.2)),
    ))
    fig.add_hline(y=0, line_color=T["text_muted"], line_width=1)
    fig.update_yaxes(title_text="₹ per Order")
    return _base_layout(fig, title, height=360)


def chart_sla_comparison(night: dict, day: dict) -> go.Figure:
    """Grouped bar revealing the promised vs delivered SLA paradox."""
    categories = ["Promised SLA (min)", "Actual Avg Delivery (min)"]
    fig = go.Figure([
        go.Bar(
            name=f"Night ({night['on_time_pct']:.1f}% on-time)",
            x=categories,
            y=[night["avg_promised_min"], night["avg_delivered_min"]],
            marker_color=T["night_color"],
            text=[f"{night['avg_promised_min']:.1f}m", f"{night['avg_delivered_min']:.2f}m"],
            textposition="outside",
            textfont=dict(color=T["text_primary"]),
        ),
        go.Bar(
            name=f"Day ({day['on_time_pct']:.1f}% on-time)",
            x=categories,
            y=[day["avg_promised_min"], day["avg_delivered_min"]],
            marker_color=T["day_color"],
            text=[f"{day['avg_promised_min']:.1f}m", f"{day['avg_delivered_min']:.2f}m"],
            textposition="outside",
            textfont=dict(color=T["text_primary"]),
        ),
    ])
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Minutes", range=[0, 19])
    return _base_layout(fig, "Why Night On-Time % Looks Higher: SLA Paradox", height=320)


def chart_store_density_scatter(store_df: pd.DataFrame) -> go.Figure:
    """Scatter of avg orders/store-night vs CM/night order across all 16 night-enabled stores."""
    fig = go.Figure()
    for city, grp in store_df.groupby("city"):
        fig.add_trace(go.Scatter(
            x=grp["avg_orders_per_night"],
            y=grp["cm_per_order"],
            mode="markers+text",
            name=city,
            text=grp["store_id"],
            textposition="top center",
            textfont=dict(size=9, color=T["text_secondary"]),
            marker=dict(
                size=14,
                color=config.CITY_COLORS.get(city, T["accent_blue"]),
                line=dict(color=T["text_primary"], width=1),
                opacity=0.92,
            ),
            hovertemplate=(
                "<b>%{text}</b> (" + city + ")<br>"
                "Avg Orders/Night: %{x:.1f}<br>"
                "CM/Order: ₹%{y:+.2f}<br>"
                "Store Cost/Order: ₹%{customdata:.2f}<extra></extra>"
            ),
            customdata=grp["store_cost_per_order"],
        ))
    fig.add_hline(y=0, line_dash="dash", line_color=T["positive"], annotation_text="Breakeven (₹0)")
    fig.update_xaxes(title_text="Avg Orders per Store-Night")
    fig.update_yaxes(title_text="Contribution Margin per Night Order (₹)")
    return _base_layout(fig, "Fixed-Cost Dilution: Store Density vs Profitability", height=370)


def chart_refund_comparison(ref_df: pd.DataFrame) -> go.Figure:
    """Grouped bar comparing accurate linked refund rate vs naive timestamp rate."""
    fig = go.Figure([
        go.Bar(
            name="Linked by order_id (Verified)",
            x=ref_df["period"],
            y=ref_df["refund_gmv_rate_pct"],
            marker_color=T["night_color"],
            text=[f"{v:.2f}%" for v in ref_df["refund_gmv_rate_pct"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"]),
        ),
        go.Bar(
            name="Naive refund timestamp (Incorrect)",
            x=ref_df["period"],
            y=ref_df["naive_refund_rate_pct"],
            marker_color=T["text_muted"],
            text=[f"{v:.2f}%" for v in ref_df["naive_refund_rate_pct"]],
            textposition="outside",
            textfont=dict(color=T["text_secondary"]),
        ),
    ])
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Refunded GMV % of GMV", range=[0, ref_df[["refund_gmv_rate_pct", "naive_refund_rate_pct"]].to_numpy().max() * 1.32])
    return _base_layout(fig, "Refund Rate: Verified Order Linkage vs Naive Trap", height=320)


def chart_customer_segments(seg_df: pd.DataFrame) -> go.Figure:
    """Customer share vs GMV share by night frequency segment."""
    fig = go.Figure([
        go.Bar(
            name="% of Night Customers",
            x=seg_df["segment"].astype(str),
            y=seg_df["customer_share_pct"],
            marker_color=T["day_color"],
            text=[f"{v:.1f}%" for v in seg_df["customer_share_pct"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"], size=11),
        ),
        go.Bar(
            name="% of Night GMV",
            x=seg_df["segment"].astype(str),
            y=seg_df["gmv_share_pct"],
            marker_color=T["night_color"],
            text=[f"{v:.1f}%" for v in seg_df["gmv_share_pct"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"], size=11),
        ),
    ])
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Share (%)", range=[0, max(seg_df["customer_share_pct"].max(), seg_df["gmv_share_pct"].max()) * 1.25])
    return _base_layout(fig, "Night Customer Segments: Users vs GMV Share", height=340)


def chart_frequency_histogram(freq_df: pd.DataFrame) -> go.Figure:
    """Distribution of night order count per night customer."""
    fig = go.Figure(go.Bar(
        x=freq_df["bucket_label"],
        y=freq_df["customers"],
        marker_color=T["accent_indigo"],
        marker_line_width=0,
        hovertemplate="<b>%{x} night orders</b><br>Customers: %{y:,.0f}<extra></extra>",
    ))
    fig.update_xaxes(title_text="Night Orders Placed Since Launch")
    fig.update_yaxes(title_text="Customers")
    return _base_layout(fig, "Night Order Frequency Distribution", height=340)


def chart_weekly_customers(weekly_cust_df: pd.DataFrame) -> go.Figure:
    """Stacked bar of new vs returning night customers by week."""
    fig = go.Figure([
        go.Bar(name="Returning", x=weekly_cust_df["week_num"], y=weekly_cust_df["returning_night_customers"], marker_color=T["night_color"]),
        go.Bar(name="New to Night", x=weekly_cust_df["week_num"], y=weekly_cust_df["new_night_customers"], marker_color=T["day_color"]),
    ])
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title_text="Week Number (Since Launch)", dtick=1)
    fig.update_yaxes(title_text="Active Night Customers")
    return _base_layout(fig, "Weekly Night Customers: New vs Returning", height=330)


def chart_experiment_paradox(group_df: pd.DataFrame, lift_pct: float | None = None) -> go.Figure:
    """Side-by-side comparison of orders/user vs variable CM/user with dynamic title."""
    colors = [T["day_color"], T["night_color"]]
    labels = ["Control (₹25 fee)", "Free Delivery (₹0 fee)"]
    if lift_pct is None and len(group_df) >= 2:
        g_map = dict(zip(group_df["group"], group_df["orders_per_user"]))
        ct, fd = g_map.get("control", 0.0), g_map.get("free_delivery", 0.0)
        lift_pct = (fd - ct) / ct * 100.0 if ct else 0.0
    title = f"Orders per Assigned User ({lift_pct:+.2f}% Lift)" if lift_pct is not None else "Orders per Assigned User"
    fig = go.Figure(go.Bar(
        name="Orders / Assigned User",
        x=labels,
        y=group_df["orders_per_user"],
        marker_color=colors,
        text=[f"{v:.4f}" for v in group_df["orders_per_user"]],
        textposition="outside",
        textfont=dict(color=T["text_primary"]),
    ))
    fig.update_yaxes(title_text="Night Orders per Assigned User", range=[0, group_df["orders_per_user"].max() * 1.28])
    fig.update_layout(showlegend=False)
    return _base_layout(fig, title, height=310)


def chart_experiment_cm(group_df: pd.DataFrame, cm_lift_pct: float | None = None) -> go.Figure:
    """Variable contribution margin per assigned user with dynamic title."""
    colors = [T["positive"], T["warning"]]
    labels = ["Control (₹25 fee)", "Free Delivery (₹0 fee)"]
    if cm_lift_pct is None and len(group_df) >= 2:
        g_map = dict(zip(group_df["group"], group_df["variable_cm_per_user"]))
        ct, fd = g_map.get("control", 0.0), g_map.get("free_delivery", 0.0)
        cm_lift_pct = (fd - ct) / ct * 100.0 if ct else 0.0
    title = f"Variable CM per Assigned User ({cm_lift_pct:+.1f}% Change)" if cm_lift_pct is not None else "Variable CM per Assigned User"
    fig = go.Figure(go.Bar(
        x=labels,
        y=group_df["variable_cm_per_user"],
        marker_color=colors,
        text=[f"₹{v:.2f}" for v in group_df["variable_cm_per_user"]],
        textposition="outside",
        textfont=dict(color=T["text_primary"]),
    ))
    fig.update_yaxes(title_text="Variable CM per Assigned User (₹)", range=[0, group_df["variable_cm_per_user"].max() * 1.28])
    fig.update_layout(showlegend=False)
    return _base_layout(fig, title, height=310)


def chart_experiment_city_lift(city_exp_df: pd.DataFrame) -> go.Figure:
    """Order lift % vs variable CM delta by city."""
    fig = go.Figure([
        go.Bar(
            name="Order Lift (%)",
            x=city_exp_df["city"],
            y=city_exp_df["order_lift_pct"],
            marker_color=T["night_color"],
            text=[f"{v:+.1f}%" for v in city_exp_df["order_lift_pct"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"]),
        ),
        go.Bar(
            name="Var CM Δ / User (₹)",
            x=city_exp_df["city"],
            y=city_exp_df["var_cm_diff_per_user"],
            marker_color=T["negative"],
            text=[f"₹{v:+.1f}" for v in city_exp_df["var_cm_diff_per_user"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"]),
        ),
    ])
    fig.add_hline(y=0, line_color=T["text_muted"], line_width=1)
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="% Lift  |  ₹ Change per User")
    return _base_layout(fig, "Experiment Impact by City: Volume Lift vs Margin Delta", height=340)


def chart_scenario_comparison(by_city_df: pd.DataFrame) -> go.Figure:
    """Baseline vs proposed night CM per order by city."""
    fig = go.Figure([
        go.Bar(
            name="Baseline CM / Order",
            x=by_city_df["city"],
            y=by_city_df["base_cm_po"],
            marker_color=T["text_muted"],
            text=[f"₹{v:+.1f}" for v in by_city_df["base_cm_po"]],
            textposition="outside",
            textfont=dict(color=T["text_secondary"]),
        ),
        go.Bar(
            name="Proposed CM / Order",
            x=by_city_df["city"],
            y=by_city_df["proposed_cm_po"],
            marker_color=[T["positive"] if v >= 0 else T["negative"] for v in by_city_df["proposed_cm_po"]],
            text=[f"₹{v:+.1f}" for v in by_city_df["proposed_cm_po"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"]),
        ),
    ])
    fig.add_hline(y=0, line_color=T["text_muted"], line_width=1.2)
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Contribution Margin per Night Order (₹)")
    return _base_layout(fig, "Decision Lab: Baseline vs Proposed CM / Night Order", height=350)


def chart_daily_night_cm(daily_df: pd.DataFrame) -> go.Figure:
    """Daily night orders and CM/order trend since launch."""
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=daily_df["date_ist"],
        y=daily_df["night_orders"],
        name="Night Orders",
        marker_color="rgba(249,115,22,0.45)",
        yaxis="y",
    ))
    fig.add_trace(go.Scatter(
        x=daily_df["date_ist"],
        y=daily_df["cm_per_order"],
        name="CM / Order (₹)",
        mode="lines+markers",
        line=dict(color=T["accent_blue"], width=2),
        marker=dict(size=4),
        yaxis="y2",
    ))
    fig.update_layout(
        yaxis=dict(title="Night Orders", gridcolor="rgba(36,50,77,0.45)"),
        yaxis2=dict(title="CM / Order (₹)", overlaying="y", side="right", showgrid=False, zeroline=True, zerolinecolor=T["negative"]),
    )
    return _base_layout(fig, "Daily Night Order Volume & Profitability Trend", height=330)


def chart_rider_utilization(rider_city_df: pd.DataFrame) -> go.Figure:
    """Night orders per active rider by city (utilization gap)."""
    df = rider_city_df.sort_values("orders_per_rider", ascending=True)
    colors = [config.CITY_COLORS.get(c, T["accent_blue"]) for c in df["city"]]
    fig = go.Figure(go.Bar(
        x=df["orders_per_rider"],
        y=df["city"],
        orientation="h",
        marker_color=colors,
        text=[f"{v:.1f} orders/rider" for v in df["orders_per_rider"]],
        textposition="outside",
        textfont=dict(color=T["text_primary"], size=11),
        customdata=df[["active_riders", "avg_delivered_min", "on_time_pct"]],
        hovertemplate=(
            "<b>%{y}</b><br>Orders/Rider: %{x:.1f}<br>Active Riders: %{customdata[0]}<br>"
            "Avg Delivery: %{customdata[1]:.2f}m<br>On-Time: %{customdata[2]:.1f}%<extra></extra>"
        ),
    ))
    fig.update_xaxes(title_text="Night Orders per Rider (Since Launch)", range=[0, df["orders_per_rider"].max() * 1.32])
    return _base_layout(fig, "Rider Workload Utilization by City (Night)", height=300)


def chart_promo_comparison(promo_df: pd.DataFrame) -> go.Figure:
    """Variable CM/order for promo vs organic orders (Night & Day)."""
    fig = go.Figure()
    for p_name, color in [("No Promo", T["positive"]), ("NIGHT15", T["night_color"]), ("SAVE15", T["day_color"])]:
        sub = promo_df.loc[promo_df["promo_code"] == p_name]
        if sub.empty:
            continue
        fig.add_trace(go.Bar(
            name=p_name,
            x=sub["period"],
            y=sub["avg_variable_cm"],
            marker_color=color,
            text=[f"₹{v:.1f}" for v in sub["avg_variable_cm"]],
            textposition="outside",
            textfont=dict(color=T["text_primary"], size=11),
            customdata=sub[["avg_discount", "aov", "order_share_pct"]],
            hovertemplate=(
                f"<b>%{{x}} — {p_name}</b><br>Var CM/Order: ₹%{{y:.2f}}<br>"
                "Avg Discount: ₹%{customdata[0]:.2f}<br>AOV: ₹%{customdata[1]:.2f}<br>"
                "Share: %{customdata[2]:.1f}%<extra></extra>"
            ),
        ))
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Variable CM / Order (₹)", range=[0, promo_df["avg_variable_cm"].max() * 1.28])
    return _base_layout(fig, "Promo Code Impact: Variable CM / Order", height=320)


def chart_cohort_heatmap(cohort_matrix: pd.DataFrame) -> go.Figure:
    """Acquisition cohort retention heatmap (W9–W16 night customers)."""
    z = cohort_matrix.to_numpy(dtype=float)
    text = [[f"{v:.0f}%" if pd.notna(v) else "" for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z,
        x=list(cohort_matrix.columns),
        y=list(cohort_matrix.index),
        text=text,
        texttemplate="%{text}",
        textfont=dict(color="#F8FAFC", size=11),
        colorscale=[
            [0.0, "#111A2C"],
            [0.25, "#1E3A5F"],
            [0.6, "#C2410C"],
            [1.0, "#F97316"],
        ],
        zmin=0,
        zmax=100,
        hoverongaps=False,
        colorbar=dict(title="Retention %", ticksuffix="%"),
    ))
    fig.update_xaxes(title_text="Weeks Since First Night Order", side="bottom")
    fig.update_yaxes(title_text="Acquisition Cohort", autorange="reversed")
    return _base_layout(fig, "Night Customer Weekly Cohort Retention (W9–W16)", height=340)


def chart_mov_curve(mov_df: pd.DataFrame, active_threshold: float = 599.0) -> go.Figure:
    """% of night orders qualifying for free delivery vs avg realized fee by MOV threshold."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=mov_df["mov_threshold_inr"],
        y=mov_df["qualifying_orders_pct"],
        name="% Orders Free (≥ MOV)",
        mode="lines+markers",
        line=dict(color=T["night_color"], width=2.2),
        yaxis="y",
    ))
    fig.add_trace(go.Scatter(
        x=mov_df["mov_threshold_inr"],
        y=mov_df["avg_realized_fee_at_25"],
        name="Avg Realized Fee (₹)",
        mode="lines+markers",
        line=dict(color=T["positive"], width=2.2, dash="dot"),
        yaxis="y2",
    ))
    fig.add_vline(
        x=active_threshold, line_color=T["accent_amber"], line_dash="dash",
        annotation_text=f"MOV ₹{int(active_threshold)}", annotation_position="top right",
    )
    fig.update_layout(
        yaxis=dict(title="% Orders Qualifying Free", range=[0, 105], gridcolor="rgba(36,50,77,0.45)"),
        yaxis2=dict(title="Avg Realized Fee (₹)", overlaying="y", side="right", range=[0, 27], showgrid=False),
    )
    fig.update_xaxes(title_text="Minimum Order Value Threshold (₹)")
    return _base_layout(fig, "MOV Threshold Trade-off: Free-Delivery Reach vs Fee Recovery", height=320)


def chart_weekly_experiment_lift(weekly_lift_df: pd.DataFrame) -> go.Figure:
    """Weekly free-delivery night-order lift % with 95% CI error bars (novelty decay)."""
    fig = go.Figure()
    upper = (weekly_lift_df["ci_95_high_pct"] - weekly_lift_df["lift_pct"]).tolist()
    lower = (weekly_lift_df["lift_pct"] - weekly_lift_df["ci_95_low_pct"]).tolist()
    colors = [T["positive"] if lo > 0 else T["text_muted"] for lo in weekly_lift_df["ci_95_low_pct"]]

    fig.add_trace(go.Bar(
        x=weekly_lift_df["week_label"],
        y=weekly_lift_df["lift_pct"],
        marker_color=colors,
        error_y=dict(type="data", symmetric=False, array=upper, arrayminus=lower, color=T["text_primary"], thickness=1.5),
        text=[f"{v:+.1f}%" for v in weekly_lift_df["lift_pct"]],
        textposition="outside",
        textfont=dict(color=T["text_primary"], size=11),
        customdata=weekly_lift_df[["p_value", "treat_orders", "ctrl_orders"]],
        hovertemplate=(
            "<b>Launch %{x}</b><br>Lift: %{y:+.2f}%<br>"
            "Treat: %{customdata[1]:,} | Ctrl: %{customdata[2]:,}<br>"
            "p-value: %{customdata[0]:.4f}<extra></extra>"
        ),
    ))
    fig.add_hline(y=0, line_color=T["negative"], line_width=1.4, line_dash="dash", annotation_text="0% lift (no effect)")
    fig.update_xaxes(title_text="Weeks Since Launch (W1 = Dataset W9, W8 = Dataset W16)")
    fig.update_yaxes(title_text="Night-Order Lift % (95% CI)", range=[-15, max(weekly_lift_df["ci_95_high_pct"].max(), 20) * 1.15])
    return _base_layout(fig, "Free-Delivery Novelty Decay: Weekly Night-Order Lift (W1–W8)", height=360)


def chart_hour_band_city_cm(hb_df: pd.DataFrame) -> go.Figure:
    """Heatmap of Contribution Margin per Order by Hour Band x City."""
    piv = hb_df.pivot(index="hour_band", columns="city", values="cm_per_order")
    z = piv.to_numpy(dtype=float)
    text = [[f"₹{v:+.1f}" if pd.notna(v) else "" for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z,
        x=list(piv.columns),
        y=list(piv.index),
        text=text,
        texttemplate="%{text}",
        textfont=dict(color="#F8FAFC", size=12),
        colorscale=[
            [0.0, "#991B1B"],
            [0.35, "#334155"],
            [0.65, "#047857"],
            [1.0, "#10B981"],
        ],
        zmid=0,
        colorbar=dict(title="CM / Order (₹)"),
    ))
    fig.update_xaxes(title_text="City")
    fig.update_yaxes(title_text="Hour Band (IST)", autorange="reversed")
    return _base_layout(fig, "Contribution Margin / Order: Hour Band × City", height=320)


def chart_no_fd_counterfactual(cf_df: pd.DataFrame) -> go.Figure:
    """W5–W8 estimated CM/order WITHOUT free delivery (control economics scaled to 100% users)."""
    df = cf_df.sort_values("est_cm_per_order", ascending=True)
    colors = [T["positive"] if v >= 0 else T["negative"] for v in df["est_cm_per_order"]]
    fig = go.Figure(go.Bar(
        x=df["est_cm_per_order"],
        y=df["city"],
        orientation="h",
        marker_color=colors,
        text=[f"₹{v:+.2f} (₹{t:,.0f})" for v, t in zip(df["est_cm_per_order"], df["est_cm_total"])],
        textposition="outside",
        textfont=dict(color=T["text_primary"], size=11),
    ))
    fig.add_vline(x=0, line_color=T["text_muted"], line_width=1.2)
    mn = min(df["est_cm_per_order"].min(), -10) * 1.45
    mx = max(df["est_cm_per_order"].max(), 10) * 1.65
    fig.update_xaxes(title_text="Estimated Night CM / Order Without Free Delivery (W5–W8, ₹)", range=[mn, mx])
    return _base_layout(fig, "W5–W8 Counterfactual: Night Profitability Without Free Delivery", height=290)
