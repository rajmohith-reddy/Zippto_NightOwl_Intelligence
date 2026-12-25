# AI Judgment & Verification Note

This note honestly documents **where AI helped, where AI made a concrete error or blind spot, and how deterministic verification caught and fixed each issue.**

---

## 1. Real Error Caught in AI-Generated Code

- **False limitation claim (`src/analytics/experiment.py`):**  
  An earlier AI-authored limitation string stated:
  > *"No pre-launch night-order baseline exists (night launched Week 9), so variance reduction (CUPED) uses only randomization balance."*  
  **What was actually wrong:** While there is indeed no pre-launch *night*-order history, **Weeks 1–8 daytime orders DO exist for all 42,000 assigned users** and serve as a valid pre-launch covariate/baseline for balance checking (`t = -0.22, p = 0.8257`) and CUPED variance reduction.  
  **Fix applied:** Added the explicit W1–W8 pre-launch day-order balance check and city-mix χ² check (`p = 0.4925`) to `experiment.py`, and corrected the limitation text.

## 2. Analytical Blind Spot Caught by Independent Re-Audit

- **8-week average hid novelty decay:**  
  The first version reported the headline `+14.85%` free-delivery lift as a flat 8-week conclusion without decomposing lift week-by-week. Independent auditing revealed lift decayed monotonically from **+36.6% (W1)** to **0.0% (W8)** (pooled W7–W8: **+3.7%**, 95% CI `[−2.3%, +9.6%]`, `p = 0.23`).  
  **Lesson:** Always check time-series heterogeneity in post-launch experiments before accepting a pooled average.
- **Over-interpreting cumulative repeat rate (`85.7%`):**  
  Calling `85.7%` (ever placing ≥2 orders across 8 weeks) proof of "habitual retention" obscures that only **~32.3%** of Week-1 night customers order in any given later week and weekly volume slipped from `3,946` to `3,538`. Both metrics are now surfaced together.

## 3. Code & Runtime Issues Caught by Automated Testing / Diagnostics

1. **Keyword routing collision in local fallback (`src/ai/fallback.py`):** `"Simulate ₹30 delivery fee and 15% AOV uplift"` matched `"lift"` inside `"uplift"`, routing a scenario simulation query to the experiment branch. Caught by `pytest` (`test_ai_tools_and_fallback_analyst`) and fixed with word-boundary regex (`\blift\b`) and branch priority ordering.
2. **Hardcoded UI strings (`charts.py`, `pages.py`):** Experiment chart titles and Overview alerts initially baked in All-city numbers (`+14.85%`, `-₹52.14`) instead of reading dynamically from the active city filter. Replaced with dynamic formatted values.
3. **Closed operating hours assumption (`test_analytics.py`):** An initial test asserted 24 active hourly rows; querying DuckDB showed operations run **22 active hours** (`00:00–03:59` Night, `06:00–23:59` Day; closed `04:00–05:59 IST`).
4. **LLM provider exhaustion & latency:** OpenAI test calls returned `HTTP 429: credit_balance_exhausted` (`$0` balance). Switched to Groq's OpenAI-compatible endpoint (`openai/gpt-oss-120b` / `qwen/qwen3.8-27b` at `0.26s`) with transparent fallback notices and a regex **numeric-grounding audit badge** checking cited numbers against tool JSON.
5. **Security packaging lesson:** `.env` is excluded from Git (confirmed zero secrets in commit `c320351`), **but `.env` must never be included inside shared project `.zip` archives** — rotate any key that was ever zipped or pasted in chat.

## 4. Design Principle Adopted

Every official metric is computed deterministically in **Python/DuckDB** and validated with **18+ automated pytest checks**. The LLM is restricted strictly to intent selection, tool orchestration, synthesis, and executive explanation — never standalone arithmetic.
