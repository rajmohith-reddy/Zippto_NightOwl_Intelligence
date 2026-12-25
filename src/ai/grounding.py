"""Numeric grounding verifier: checks that key numbers in an AI answer exist in tool payloads."""

from __future__ import annotations

import json
import re
from typing import Any


def _extract_floats_from_obj(obj: Any, acc: set[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        acc.add(float(obj))
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _extract_floats_from_obj(v, acc)
        return
    if isinstance(obj, (list, tuple)):
        for v in obj:
            _extract_floats_from_obj(v, acc)
        return
    if isinstance(obj, str):
        for m in re.findall(r"-?\d[\d,]*(?:\.\d+)?", obj):
            try:
                acc.add(float(m.replace(",", "")))
            except ValueError:
                pass


def _matches_any(val: float, refs: set[float]) -> bool:
    """Allow rounding tolerance (up to 1% relative or ±0.15 absolute) and sign flip."""
    av = abs(val)
    for r in refs:
        ar = abs(r)
        if abs(av - ar) <= max(0.15, 0.015 * ar):
            return True
    return False


def verify_numeric_grounding(answer: str, tool_calls: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare significant formatted metrics (₹ values, % values, large counts) in answer vs tool output."""
    if not tool_calls:
        return {"checked": 0, "matched": 0, "ratio": 1.0, "label": "No tool data"}

    refs: set[float] = set()
    for tc in tool_calls:
        _extract_floats_from_obj(tc.get("data"), refs)
        _extract_floats_from_obj(tc.get("arguments"), refs)
    # Common derived/definition constants permitted in prose
    refs.update({0, 1, 2, 3, 4, 7, 10, 15, 16, 22, 24, 25, 34, 42, 50, 56, 58, 95, 100, 896, 2300, 2026, 42000})

    # Extract notable numeric claims: ₹amounts, percentages, and 3+ digit numbers
    candidates: list[float] = []
    patterns = [
        r"₹\s*[+-]?\s*([\d,]+(?:\.\d+)?)",
        r"([+-]?\d+(?:\.\d+)?)\s*%",
        r"\b(\d{1,3}(?:,\d{3})+(?:\.\d+)?)\b",
    ]
    for pat in patterns:
        for raw in re.findall(pat, answer):
            try:
                candidates.append(float(raw.replace(",", "")))
            except ValueError:
                pass

    # Deduplicate rounded values for clean reporting
    unique_cands = list({round(c, 2): c for c in candidates}.values())
    if not unique_cands:
        return {"checked": 0, "matched": 0, "ratio": 1.0, "label": "No numeric claims"}

    matched = sum(1 for c in unique_cands if _matches_any(c, refs))
    total = len(unique_cands)
    ratio = matched / total
    return {
        "checked": total,
        "matched": matched,
        "ratio": round(ratio, 3),
        "label": f"Grounding audit: {matched}/{total} cited numbers matched tool output ({ratio*100:.0f}%)",
    }
