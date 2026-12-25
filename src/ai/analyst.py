"""OpenAI/Groq tool-using AI business analyst with grounding audit, latency timing, and inline chart hints."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from src import config
from src.ai.fallback import run_local_fallback
from src.ai.grounding import verify_numeric_grounding
from src.ai.tools import TOOL_SCHEMAS, execute_tool, serialize_tool_result

load_dotenv()

SYSTEM_PROMPT = """You are **NightOwl AI**, the senior business analyst for Zippto NightOwl Intelligence (quick-commerce late-night delivery across Bengaluru, Mumbai, Gurugram, and Hyderabad).

CRITICAL RULES:
1. NEVER invent or independently calculate official metrics. Always call one or more analytical tools first and quote exact verified numbers returned by DuckDB/Python.
2. Business definitions:
   - Night = 00:00 IST inclusive to 04:00 IST exclusive. Day = all other hours.
   - Since launch = >= 28 September 2026, 00:00 IST.
   - Cleaned DELIVERED orders only (negative -R refund rows linked via parent order_id).
   - Net revenue = 22% * (GMV - discount) + delivery fee. Fixed night store cost = ₹2,300/store-night across ALL 16 night-enabled stores incl. zero-order store-nights.
   - Experiment denominator = ALL 42,000 assigned users (incl. 0-order users).
3. Structure substantive answers with these 5 markdown headings:
   - **Verified Result**
   - **Supporting Evidence**
   - **Interpretation**
   - **Recommended Action**
   - **Data Limitations**
4. Be concise, sharp with INR (₹), and surface hidden paradoxes when relevant (15m vs 10m SLA illusion, free-delivery margin erosion, NIGHT15 discount paradox, Hyderabad/Gurugram fixed-cost density & rider utilization).
"""


@dataclass
class AnalystResponse:
    answer: str
    mode: str  # "groq", "openai", or "local_fallback"
    model_used: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    latency_sec: float = 0.0
    grounding: dict[str, Any] = field(default_factory=dict)
    inline_chart: str | None = None  # e.g. "city_cm", "hourly", "experiment", "promo", "rider", "refund", "weekly"


def _resolve_llm_config(override_key: str | None = None, override_model: str | None = None) -> tuple[str | None, str | None, str, str]:
    """Return (api_key, base_url, model, provider_label). Auto-detects Groq ('gsk_...') vs OpenAI ('sk-...')."""
    load_dotenv(override=False)
    raw_override = (override_key or "").strip()
    env_openai = os.getenv("OPENAI_API_KEY", "").strip()
    env_groq = os.getenv("GROQ_API_KEY", "").strip()

    key = raw_override or env_openai or env_groq or None
    if not key:
        return None, None, (override_model or config.DEFAULT_OPENAI_MODEL), "none"

    is_groq = key.startswith("gsk_") or (not raw_override and not env_openai and bool(env_groq))
    if is_groq:
        base_url = os.getenv("GROQ_BASE_URL", config.GROQ_BASE_URL).strip() or config.GROQ_BASE_URL
        req_model = (override_model or "").strip()
        if not req_model or req_model.startswith("gpt-"):
            model = os.getenv("LLM_MODEL", config.DEFAULT_GROQ_MODEL).strip() or config.DEFAULT_GROQ_MODEL
        else:
            model = req_model
        return key, base_url, model, "groq"

    env_base = os.getenv("OPENAI_BASE_URL", "").strip() or None
    model = (override_model or os.getenv("OPENAI_MODEL") or config.DEFAULT_OPENAI_MODEL).strip()
    return key, env_base, model, "openai"


def _format_llm_error(exc: Exception) -> str:
    code = getattr(exc, "code", None)
    status = getattr(exc, "status_code", None)
    if code == "credit_balance_exhausted" or "no credits remaining" in str(exc).lower():
        return (
            "OpenAI account has $0 credits remaining (HTTP 429: credit_balance_exhausted). "
            "Answered using verified local DuckDB tools."
        )
    detail = f"HTTP {status}, {code}" if (status or code) else type(exc).__name__
    return f"LLM request failed ({detail}); answered using verified local DuckDB tools."


def _pick_inline_chart(tool_calls: list[dict[str, Any]]) -> str | None:
    """Choose a matching Plotly visualization to render inline under the AI response."""
    names = [tc.get("tool") for tc in tool_calls]
    for target, chart_id in [
        ("get_experiment_results", "experiment"),
        ("get_promo_performance", "promo"),
        ("get_rider_utilization", "rider"),
        ("get_refund_analysis", "refund"),
        ("get_hourly_distribution", "hourly"),
        ("get_weekly_trends", "weekly"),
        ("get_contribution_margin_breakdown", "city_cm"),
        ("get_city_performance", "city_cm"),
        ("get_night_day_comparison", "sla"),
    ]:
        if target in names:
            return chart_id
    return None


def _finalize(answer: str, mode: str, model_used: str, tool_calls: list[dict[str, Any]], t0: float, error: str | None = None) -> AnalystResponse:
    return AnalystResponse(
        answer=answer,
        mode=mode,
        model_used=model_used,
        tool_calls=tool_calls,
        error=error,
        latency_sec=round(time.perf_counter() - t0, 2),
        grounding=verify_numeric_grounding(answer, tool_calls),
        inline_chart=_pick_inline_chart(tool_calls),
    )


def ask_nightowl(
    question: str,
    chat_history: list[dict[str, str]] | None = None,
    api_key: str | None = None,
    model: str | None = None,
    max_tool_rounds: int = 5,
) -> AnalystResponse:
    """Execute tool-calling LLM analyst loop (Groq or OpenAI) with grounding verification."""
    t0 = time.perf_counter()
    resolved_key, base_url, selected_model, provider = _resolve_llm_config(api_key, model)

    if not resolved_key:
        ans, calls = run_local_fallback(question)
        return _finalize(
            ans, "local_fallback", "verified-local-router", calls, t0,
            error="No API key configured (OPENAI_API_KEY or GROQ_API_KEY) — executed verified DuckDB tools via local analyst mode.",
        )

    client = OpenAI(api_key=resolved_key, base_url=base_url) if base_url else OpenAI(api_key=resolved_key)
    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in (chat_history or [])[-8:]:
        role, content = msg.get("role"), msg.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": question})

    recorded_calls: list[dict[str, Any]] = []
    try:
        for _ in range(max_tool_rounds):
            resp = client.chat.completions.create(
                model=selected_model,
                messages=messages,
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
                temperature=0.2,
            )
            assistant_msg = resp.choices[0].message
            tool_calls = assistant_msg.tool_calls or []

            if not tool_calls:
                return _finalize(assistant_msg.content or "", provider, selected_model, recorded_calls, t0)

            messages.append({
                "role": "assistant",
                "content": assistant_msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in tool_calls
                ],
            })
            for tc in tool_calls:
                try:
                    fn_args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    fn_args = {}
                result = execute_tool(tc.function.name, fn_args)
                recorded_calls.append(result)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": serialize_tool_result(result),
                })

        final_resp = client.chat.completions.create(model=selected_model, messages=messages, temperature=0.2)
        return _finalize(final_resp.choices[0].message.content or "", provider, selected_model, recorded_calls, t0)
    except Exception as exc:
        ans, calls = run_local_fallback(question)
        return _finalize(ans, "local_fallback", "verified-local-router", calls, t0, error=_format_llm_error(exc))
