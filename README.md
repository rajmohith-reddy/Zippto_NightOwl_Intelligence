# Zippto NightOwl Intelligence

**AI-Powered Late-Night Quick-Commerce Intelligence & Decision-Support Platform**

Built on the **Zippto Night Owl v1.1** dataset (**340,249** raw order rows across 16 weeks, `3 August – 22 November 2026 IST`, covering Bengaluru, Mumbai, Gurugram, and Hyderabad).

> **Lead Recommendation ([CFO Memo](docs/cfo_memo.md)):** End unconditional free night delivery, consolidate or close low-density night dark stores in **Gurugram** and **Hyderabad**, and keep **Bengaluru** and **Mumbai** on a 30-day profitability review with a **₹599 MOV** threshold.

---

## How It Works (Architecture)

```text
data/raw/ (untouched CSV + JSON source files)
   │
   ▼  src/ingestion/loader.py     — Schema & 24-hour cost-sheet validation
   ▼  src/cleaning/pipeline.py    — City norm · UTC→IST · cross-source dedup ·
                                    test removal · parent order_id refund link ·
                                    16×56 store-night fixed-cost spine
   │
   ▼  data/database/nightowl.duckdb  +  data/processed/*.parquet
   │
   ├──► src/analytics/
   │       ├── queries.py         — Executive KPIs, Q1–Q12 + exact SQL, before/after DQ audit
   │       ├── operations.py      — Hour-band × city margin, rider utilization, promo ROI, MOV curve
   │       ├── customers.py       — Segments, repeat rate, day/night overlap, W9–W16 cohort heatmap
   │       ├── experiment.py      — Novelty decay, Welch t-test, bootstrap CI, balance checks, counterfactual
   │       └── scenarios.py       — Unit-economics levers, MOV threshold & store-closure simulators
   │
   ├──► src/ai/ (Glass-Box Tool-Calling Analyst)
   │       ├── tools.py           — 12 verified DuckDB tools (LLM never does standalone math)
   │       ├── analyst.py         — Auto-detects Groq (gsk_...) or OpenAI (sk-...) · latency timing
   │       ├── grounding.py       — Numeric-grounding audit (matches cited ₹ / % / counts vs tool JSON)
   │       └── fallback.py        — 14+ intent verified local DuckDB router (zero-downtime fallback)
   │
   └──► app.py + src/dashboard/ + src/visualization/charts.py
           — Dark-mode SaaS UI (midnight navy + subtle orange), 7 pages, 4 global filters,
             inline Plotly charts & expandable SQL/JSON tool-evidence drawers
```

**Core Design Principle:** Every official metric is computed deterministically in **Python/DuckDB** and validated by **19 automated tests**. The LLM handles only intent routing, tool selection, synthesis, and strategic explanation — structured into **Verified Result · Supporting Evidence · Interpretation · Recommended Action · Data Limitations**.

---

## Key Headline Findings

### 1. Free-Delivery Lift Was a Novelty Effect (Disappeared by Week 8)
Across **all 42,000 assigned users** (`21,098` `free_delivery`, `20,902` `control`), the headline **+14.85%** 8-week average lift hides sharp week-by-week decay:

| Week Since Launch | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 | **W7–W8 Pooled** |
|-------------------|----|----|----|----|----|----|----|----|------------------|
| **Night-Order Lift** | +36.6% | +27.2% | +12.1% | +14.4% | +10.2% | +12.5% | +7.5% | **0.0%** | **+3.7%** *(95% CI: −2.3% to +9.6%, p = 0.23)* |

- **Randomization verified:** Group split SRM (`p = 0.34`), city mix (`p = 0.49`), pre-launch W1–W8 day orders/user (`p = 0.83`).
- **Margin erosion:** Night margin/order (before store cost) drops **−₹24.73** (`₹61.99 → ₹37.26`); **Day + Night margin/user** drops **−₹7.47** (`95% CI: −₹13.77 to −₹1.16`, `p = 0.020`).
- **No conversion or AOV lift:** Conversion `+0.35 pp` (`p = 0.38`), AOV `+₹0.99` (`p = 0.71`).
- **W5–W8 without free delivery:** **Bengaluru (`+₹6.82/ord`)** and **Mumbai (`+₹2.14/ord`)** turn profitable; **Gurugram (`−₹47.49/ord`)** and **Hyderabad (`−₹41.97/ord`)** remain deeply unprofitable.
- **No daytime habit halo:** Day orders/user are identical with night orders (**3.439**) vs without (**3.437**).

### 2. Other Major Business Paradoxes Uncovered
- **Fixed-Cost Density Trap:** Night orders earn **+₹48.71/order** *before* fixed store cost, yet lose **−₹21.52/order (−₹6.32L total)** because `₹2,300/store-night` (`₹20.61L` total) must be spread over low density. Breakeven is **~46–47 orders/store-night**: Gurugram (`23.4`) and Hyderabad (`22.6`) drive **₹5.29L (84%)** of the loss, while Bengaluru's `SBEN01` (`46.2/night`) is already profitable (`+₹0.25/order`).
- **SLA Promise Illusion:** Night on-time (**80.31%**) beats Day (**66.58%**) solely because the promised SLA is 50% looser (**15 min vs 10 min**). Actual deliveries are **3.39 min slower** at night (`12.51m` vs `9.12m`).
- **Promo Code Paradox (`NIGHT15` / `SAVE15`):** Flat promos give **zero AOV lift** (`₹472.33` vs `₹475.68` organic at night) while cutting variable CM/order by **~₹14**.
- **2.0× Rider Workload Imbalance:** Identical 60-rider rosters deliver **167.8 night orders/rider** in Bengaluru vs **84.3** in Hyderabad.
- **Cumulative Repeat Rate Trap:** **85.72%** placed 2+ orders across 8 weeks, **not** proof of steady habit — W1 cohort weekly active retention averages **~32.3%**, and weekly night orders slipped from `3,946` (W9) to `3,538` (W16).

---

## Verified Answers to All 12 Mandatory Questions

| # | Question | Verified Answer |
|---|----------|-----------------|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | **#1 Bengaluru** ₹32.12M · **#2 Mumbai** ₹29.16M · **#3 Gurugram** ₹17.02M · **#4 Hyderabad** ₹16.82M |
| 3 | Night order share since launch | **16.89%** (`29,343 / 173,726`) |
| 4 | AOV (GMV) since launch | **Night:** ₹475.08 · **Day:** ₹575.30 |
| 5 | On-time delivery % since launch | **Night:** 80.31% · **Day:** 66.58% |
| 6 | Contribution margin / order since launch | **Night:** −₹21.52 · **Day:** +₹97.17 |
| 7 | Most negative city (night CM / order) | **Hyderabad** (−₹52.14 / night order) |
| 8 | Night repeat rate (2+ night orders) | **85.72%** (`7,687 / 8,968`) |
| 9 | Refund rate (refunded GMV % of GMV) | **Night:** 2.72% · **Day:** 1.81% *(linked via parent `order_id`)* |
| 10 | Duplicate order rows removed | **3,702** *(3,685 if test rows dropped first)* |
| 11 | Raw rows stamped in UTC | **102,224** *(100% `legacy_pos` ending in `Z`)* |
| 12 | Free-delivery experiment (orders/user & lift) | **Free:** `0.7467` · **Control:** `0.6501` · **+14.85%** *(all 42,000 users)* |

Full exact figures and copy-pasteable DuckDB SQL for every question: **[docs/answers.md](docs/answers.md)**.

---

## Dashboard Modules (7 Pages + 4 Global Filters)

Global sidebar filters: **City** · **Hour Band** · **Week Range (`W1–W16`)** · **Experiment Group (`All / control / free_delivery`)**.

1. **Overview** — Executive KPIs, active slice strip, dynamic alert callouts, 16-week stacked trend, ranked city Net GMV, Night unit-economics waterfall, Night vs Day scorecard.
2. **Night Operations** — 24-hour IST distribution, SLA paradox, Night CM by city, 16-store fixed-cost density scatter, **Hour Band × City margin heatmap & table**, **rider utilization**, **promo code ROI**, refund linkage comparison, full 16-store economics table.
3. **Customer Intelligence** — Repeat rate & walkthrough-trap callout, segments vs GMV share, frequency histogram, weekly new vs returning, day/night overlap, **W9–W16 acquisition cohort retention heatmap**.
4. **Experiments** — **Weekly novelty-decay lift chart (95% CI)**, complete **6-row readout table (95% CIs)**, **randomization balance checks**, **W5–W8 no-free-delivery counterfactual**, bootstrap 95% CI, city-level p-values, day spillover check, and limitations.
5. **Decision Lab (3 Modes)** — **Unit-Economics Levers** (with 4 presets & breakeven/store-night), **MOV Free-Delivery Threshold** (actual night GMV distribution curve), and **Store-by-Store Closure** (pick specific dark stores + demand recapture %).
6. **Ask NightOwl AI** — Tool-calling Groq/OpenAI analyst backed by **12 verified DuckDB tools**, **numeric-grounding audit pill**, **response latency pill**, **inline Plotly charts**, expandable SQL/JSON evidence drawer, and automatic local fallback.
7. **Data Quality & Methodology** — Single **before/after DQ audit table**, all 12 mandatory answers + SQL, CSV/JSON downloads, raw city spelling audit, schema inventory, plus embedded readers for the **CFO Decision Memo** and **AI Judgment Note**.

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Create / activate virtual environment & install pinned dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configure API key (auto-detects Groq gsk_... OR OpenAI sk-...)
Copy-Item .env.example .env
# Edit .env with GROQ_API_KEY (recommended: qwen/qwen3.8-27b ~0.3s or openai/gpt-oss-120b)
# or a funded OPENAI_API_KEY (gpt-4o-mini / gpt-4o)

# 3. Build the DuckDB database & processed Parquet tables (requires dataset in data/raw/)
python -m src.cleaning.pipeline

# 4. Run all 19 automated tests (boundaries, pipeline, metrics, novelty decay, simulators, AI tools)
pytest -v

# 5. Launch the dashboard
streamlit run app.py           # HTTP:  http://localhost:8501
.\run_https.ps1                # HTTPS: https://localhost:8501 (self-signed local cert)
```

---

## Documentation Links

- **[docs/cfo_memo.md](docs/cfo_memo.md)** — One-page executive CFO decision memo
- **[docs/ai_judgment.md](docs/ai_judgment.md)** — Honest log of AI errors caught, fixes, and verification discipline
- **[docs/methodology.md](docs/methodology.md)** — Exact business definitions, cleaning funnel, sensitivity notes, and limitations
- **[docs/answers.md](docs/answers.md)** — All 12 mandatory questions with exact DuckDB SQL queries

---

## Project Structure

```text
Zippto_NightOwl_Intelligence/
├── app.py                        # Streamlit entrypoint, 4 global filters & provider settings
├── requirements.txt              # Pinned package versions
├── run_https.ps1                 # Local HTTPS launcher (certs/ is gitignored)
├── .env.example                  # Groq / OpenAI key template
├── .streamlit/config.toml        # Native midnight-navy + subtle orange dark theme
├── .github/workflows/ci.yml      # GitHub Actions CI workflow
├── docs/                         # cfo_memo.md · ai_judgment.md · methodology.md · answers.md
├── src/
│   ├── config.py                 # Paths, business constants, city map, theme & LLM defaults
│   ├── ingestion/loader.py       # Raw CSV/JSON loader & schema validation
│   ├── cleaning/pipeline.py      # Cleaning, UTC→IST, dedup, refund link, store-night spine, DuckDB build
│   ├── analytics/                # queries.py · operations.py · customers.py · experiment.py · scenarios.py
│   ├── ai/                       # tools.py (12 tools) · analyst.py · grounding.py · fallback.py
│   ├── visualization/charts.py   # Dark-mode Plotly charts with dynamic filtered titles
│   └── dashboard/                # styles.py · pages.py (all 7 pages)
└── tests/                        # test_boundaries.py · test_pipeline.py · test_analytics.py (19 tests)
```

> **Fresh-clone & cloud ready:** Processed Parquet tables (`~24.5 MB`) are included in `data/processed/`, so `app.py` automatically builds `data/database/nightowl.duckdb` on first boot with zero extra setup. Raw files (`data/raw/`), `.env`, `certs/`, `*.zip`, `dist/`, and `.venv/` remain excluded via `.gitignore`. For **Streamlit Community Cloud** deployment (automatic trusted `https://`), set **Main file:** `app.py` and add `GROQ_API_KEY` or `OPENAI_API_KEY` in **App Settings → Secrets**.

## Report and main dashboard

- [Report PDF](docs/report.pdf): CFO memo, data quality, unit economics, the 12 answers, experiment readout and AI judgment.
- The **Dashboard** page filters all six KPIs by city, hour band, week and experiment group, with drill-down to orders.
