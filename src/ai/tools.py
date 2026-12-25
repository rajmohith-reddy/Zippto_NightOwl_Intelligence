"""OpenAI function-calling tool schemas and verified Python/DuckDB executors."""

from __future__ import annotations

import json
from typing import Any

from src.analytics.customers import get_customer_intelligence
from src.analytics.experiment import analyze_experiment
from src.analytics.operations import get_night_mov_curve, get_promo_performance, get_rider_utilization
from src.analytics.queries import (
    compute_mandatory_answers,
    get_city_performance,
    get_executive_summary,
    get_refund_analysis,
    get_store_night_performance,
    load_dq_summary,
)
from src.analytics.scenarios import ScenarioInputs, simulate_night_scenario

CITY_ENUM = ["All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
PERIOD_ENUM = ["All", "Night", "Day"]

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_overall_business_metrics",
            "description": "Retrieve verified top-line KPIs: delivered orders, GMV, refunds, net GMV, night share, AOV, on-time %, refund rate, and contribution margin. Use for executive overviews or filtered city KPIs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": CITY_ENUM, "description": "Optional canonical city filter."},
                    "since_launch_only": {"type": "boolean", "description": "True for orders >= 2026-09-28 00:00 IST (default true), false for all 16 weeks."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_city_performance",
            "description": "Compare all 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad) on orders, net GMV rank, AOV, on-time %, refund rate, fixed store cost, and contribution margin per order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {"type": "string", "enum": PERIOD_ENUM, "description": "Filter to Night (00:00-03:59 IST), Day, or All."},
                    "since_launch_only": {"type": "boolean", "description": "True for since launch (default true)."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_night_day_comparison",
            "description": "Compare Night vs Day orders, AOV, SLA promised vs actual delivery minutes, on-time %, refund rate, rider cost, and contribution margin per order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": CITY_ENUM, "description": "Optional city filter."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_contribution_margin_breakdown",
            "description": "Detailed unit-economics waterfall and store-level night profitability (net revenue, discounts, delivery fee, rider cost, packaging cost, and allocated fixed night store cost including zero-order store-nights).",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": CITY_ENUM, "description": "Optional city filter."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_repeat_metrics",
            "description": "Retrieve night customer repeat rate (2+ orders), frequency segments (1x Trial to 8+ Power Owl), city repeat rates, and day+night customer overlap.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": CITY_ENUM, "description": "Optional city filter."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_refund_analysis",
            "description": "Analyze refund rate (refunded GMV % of GMV) by period, city, and SLA status (on-time vs late), linked to parent order_id vs naive refund timestamp.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": CITY_ENUM, "description": "Optional city filter."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_experiment_results",
            "description": "Analyze the free-delivery night experiment: orders per assigned user (all 42,000 users in denominator), % lift, Welch t-test p-value, 95% CI, SRM check, activation vs frequency, city lift, and variable CM per user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "enum": CITY_ENUM, "description": "Optional city filter."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_scenario_simulation",
            "description": "Simulate a business decision scenario for night delivery profitability (delivery fee override, discount %, rider cost %, store cost %, AOV uplift %, order volume %, refund drag toggle).",
            "parameters": {
                "type": "object",
                "properties": {
                    "city_filter": {"type": "string", "enum": CITY_ENUM},
                    "delivery_fee_inr": {"type": "number", "description": "New average delivery fee in INR/order."},
                    "discount_change_pct": {"type": "number", "description": "% change in discount (e.g. -50 halves discounts)."},
                    "rider_cost_change_pct": {"type": "number", "description": "% change in night rider cost."},
                    "store_cost_change_pct": {"type": "number", "description": "% change in fixed night store cost."},
                    "aov_uplift_pct": {"type": "number", "description": "% uplift in night AOV."},
                    "order_volume_change_pct": {"type": "number", "description": "% change in night order volume."},
                    "include_refund_drag": {"type": "boolean"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_mandatory_answers",
            "description": "Retrieve verified answers and SQL queries for the 12 mandatory business questions (or a specific question number 1-12).",
            "parameters": {
                "type": "object",
                "properties": {
                    "question_id": {"type": "integer", "minimum": 1, "maximum": 12},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_data_quality_summary",
            "description": "Retrieve raw-to-clean data audit counts: raw rows, UTC rows, duplicate rows removed, test orders removed, city spelling fixes, refund linkage, and store-night spine.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_rider_utilization",
            "description": "Analyze night rider workload utilization (orders per rider, active riders, delivery speed, on-time %) across cities.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "enum": CITY_ENUM}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_promo_performance",
            "description": "Compare promo-code orders (NIGHT15, SAVE15) vs organic (No Promo) on order share, AOV, avg discount, refund rate, and variable CM/order.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "enum": CITY_ENUM}},
                "required": [],
            },
        },
    },
]


def _round_records(df_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for row in df_records:
        out = {}
        for k, v in row.items():
            if isinstance(v, float):
                out[k] = round(v, 2)
            else:
                out[k] = v
        cleaned.append(out)
    return cleaned


def execute_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute a verified analytical tool and return JSON-serializable evidence."""
    args = arguments or {}

    if name == "get_overall_business_metrics":
        city = args.get("city")
        since_launch_only = bool(args.get("since_launch_only", True))
        return {
            "tool": name,
            "arguments": {"city": city or "All", "since_launch_only": since_launch_only},
            "data": get_executive_summary(city=city, since_launch_only=since_launch_only),
        }

    if name == "get_city_performance":
        period = args.get("period", "All")
        since_launch_only = bool(args.get("since_launch_only", True))
        df = get_city_performance(period=period, since_launch_only=since_launch_only)
        cols = [
            "net_gmv_rank", "city", "orders", "night_share_pct", "gmv", "refunds",
            "net_gmv", "aov", "avg_discount", "avg_delivery_fee", "avg_rider_cost",
            "store_cost_per_order", "on_time_pct", "refund_rate_pct",
            "night_store_cost", "cm_total", "cm_per_order", "cm_per_order_after_refunds",
            "store_nights", "zero_order_store_nights", "avg_orders_per_store_night",
        ]
        return {
            "tool": name,
            "arguments": {"period": period, "since_launch_only": since_launch_only},
            "data": _round_records(df[cols].to_dict(orient="records")),
        }

    if name == "get_night_day_comparison":
        city = args.get("city")
        summary = get_executive_summary(city=city, since_launch_only=True)
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": {
                "city": summary["filter_city"],
                "night_share_pct": summary["night_share_pct"],
                "night": summary["by_period"].get("Night", {}),
                "day": summary["by_period"].get("Day", {}),
            },
        }

    if name == "get_contribution_margin_breakdown":
        city = args.get("city")
        summary = get_executive_summary(city=city, since_launch_only=True)
        stores = get_store_night_performance(city=city)
        city_night = get_city_performance(period="Night", since_launch_only=True)
        if city and city != "All":
            city_night = city_night.loc[city_night["city"] == city]
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": {
                "period_summary": summary["by_period"],
                "city_night": _round_records(
                    city_night[[
                        "city", "orders", "aov", "avg_discount", "avg_delivery_fee",
                        "avg_rider_cost", "store_cost_per_order", "variable_cm_per_order",
                        "cm_per_order", "cm_per_order_after_refunds", "cm_total",
                        "avg_orders_per_store_night",
                    ]].to_dict(orient="records")
                ),
                "worst_3_stores": _round_records(
                    stores.head(3)[[
                        "store_id", "city", "orders", "avg_orders_per_night",
                        "store_cost_per_order", "cm_per_order", "cm_total",
                    ]].to_dict(orient="records")
                ),
                "best_3_stores": _round_records(
                    stores.tail(3).sort_values("cm_per_order", ascending=False)[[
                        "store_id", "city", "orders", "avg_orders_per_night",
                        "store_cost_per_order", "cm_per_order", "cm_total",
                    ]].to_dict(orient="records")
                ),
            },
        }

    if name == "get_customer_repeat_metrics":
        city = args.get("city")
        ci = get_customer_intelligence(city=city)
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": {
                "total_assigned_users": ci["total_assigned_users"],
                "total_night_customers": ci["total_night_customers"],
                "repeat_night_customers": ci["repeat_night_customers"],
                "night_repeat_rate_pct": ci["night_repeat_rate_pct"],
                "night_penetration_pct": ci["night_penetration_pct"],
                "avg_night_orders_per_customer": ci["avg_night_orders_per_customer"],
                "avg_customer_aov": ci["avg_customer_aov"],
                "segments": _round_records(ci["segments"].to_dict(orient="records")),
                "city_repeat": _round_records(ci["city_repeat"].to_dict(orient="records")),
                "day_night_overlap": _round_records(ci["day_night_overlap"].to_dict(orient="records")),
            },
        }

    if name == "get_refund_analysis":
        city = args.get("city")
        ra = get_refund_analysis(city=city)
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": {
                "by_period": _round_records(ra["by_period"].to_dict(orient="records")),
                "by_period_city": _round_records(ra["by_period_city"].to_dict(orient="records")),
                "naive_comparison": _round_records(
                    ra["naive_comparison"][[
                        "period", "refund_gmv_rate_pct", "naive_refund_rate_pct",
                    ]].to_dict(orient="records")
                ),
                "by_sla_status": _round_records(ra["by_sla_status"].to_dict(orient="records")),
            },
        }

    if name == "get_experiment_results":
        city = args.get("city")
        ex = analyze_experiment(city=city)
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": {
                "filter_city": ex["filter_city"],
                "total_assigned_users": ex["total_assigned_users"],
                "primary_orders_per_user": {k: round(v, 6) if isinstance(v, float) else v for k, v in ex["primary_orders_per_user"].items()},
                "activation_rate": {k: round(v, 6) if isinstance(v, float) else v for k, v in ex["activation_rate"].items()},
                "orders_per_active_user": ex["orders_per_active_user"],
                "variable_cm_per_user": {k: round(v, 4) if isinstance(v, float) else v for k, v in ex["variable_cm_per_user"].items()},
                "day_spillover": {k: round(v, 6) if isinstance(v, float) else v for k, v in ex["day_spillover"].items()},
                "srm_check": ex["srm_check"],
                "group_summary": _round_records(ex["group_summary"].to_dict(orient="records")),
                "city_breakdown": _round_records(ex["city_breakdown"].to_dict(orient="records")),
                "limitations": ex["limitations"],
            },
        }

    if name == "run_scenario_simulation":
        inputs = ScenarioInputs(
            city_filter=str(args.get("city_filter", "All")),
            delivery_fee_inr=float(args["delivery_fee_inr"]) if args.get("delivery_fee_inr") is not None else None,
            discount_change_pct=float(args.get("discount_change_pct", 0.0)),
            rider_cost_change_pct=float(args.get("rider_cost_change_pct", 0.0)),
            store_cost_change_pct=float(args.get("store_cost_change_pct", 0.0)),
            aov_uplift_pct=float(args.get("aov_uplift_pct", 0.0)),
            order_volume_change_pct=float(args.get("order_volume_change_pct", 0.0)),
            include_refund_drag=bool(args.get("include_refund_drag", False)),
        )
        res = simulate_night_scenario(inputs)
        return {
            "tool": name,
            "arguments": res["inputs"],
            "data": {
                "baseline": res["baseline"],
                "proposed": res["proposed"],
                "delta": res["delta"],
                "by_city": _round_records(res["by_city"].to_dict(orient="records")),
                "assumptions": res["assumptions"],
            },
        }

    if name == "get_mandatory_answers":
        answers = compute_mandatory_answers(persist=False)
        qid = args.get("question_id")
        if qid is not None:
            answers = [a for a in answers if a["id"] == int(qid)]
        return {"tool": name, "arguments": args, "data": answers}

    if name == "get_data_quality_summary":
        dq = load_dq_summary()
        return {"tool": name, "arguments": {}, "data": dq}

    if name == "get_rider_utilization":
        city = args.get("city")
        ru = get_rider_utilization(city=city)
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": {
                "total_roster": ru["total_roster"],
                "workload_ratio_max_min": ru["workload_ratio_max_min"],
                "by_city": _round_records(ru["by_city"].to_dict(orient="records")),
            },
        }

    if name == "get_promo_performance":
        city = args.get("city")
        df = get_promo_performance(city=city)
        return {
            "tool": name,
            "arguments": {"city": city or "All"},
            "data": _round_records(df.to_dict(orient="records")),
        }

    raise ValueError(f"Unknown analytical tool: {name}")


def serialize_tool_result(result: dict[str, Any]) -> str:
    """Serialize tool output cleanly for OpenAI tool messages."""
    return json.dumps(result, default=str)
