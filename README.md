# Zippto NightOwl Intelligence

**AI-Powered Late-Night Commerce Intelligence & Decision-Support Platform**

Built on the **Zippto Night Owl v1.1** dataset (340,249 raw order rows across 16 weeks, Aug 3 – Nov 22, 2026 IST).

---

## Key Headline Findings

- **Scale:** **316,981** cleaned delivered orders across 16 weeks (**173,726** since launch on 28 Sep 2026 IST), with night orders (00:00–03:59 IST) already capturing **16.89%** of volume (**29,343** orders).
- **Profitability Alert:** Day orders earn **+₹97.17 CM/order**, while Night orders lose **-₹21.52 CM/order** due to higher rider cost (**₹58/order**) and fixed night dark-store cost (**₹70.23/order** across 16 stores × 56 nights = ₹20.61L). **Hyderabad** is the most negative city (**-₹52.14/night order**).
- **SLA Paradox:** Night on-time rate (**80.31%**) looks better than Day (**66.58%**), but actual average delivery is slower at night (**12.51 min** vs **9.12 min**) because the promised SLA is 15 min at night vs 10 min during day.
- **Habitual Retention:** **85.72%** night repeat rate (7,687 of 8,968 night customers placed 2+ night orders).
- **Free-Delivery Experiment Paradox:** Free delivery lifts night orders per assigned user from **0.6501 → 0.7467 (+14.85% lift, p < 1e-9)** across all 42,000 assigned users—but waiving ₹25 reduces variable CM per assigned user from **₹40.30 → ₹27.82 (-₹12.48/user)**.

---

## Product Modules

1. **Overview** — Executive KPIs, business alerts, Night vs Day scorecard, 16-week trend, city Net GMV ranking, unit economics waterfall.
2. **Night Operations** — Hourly 0–23 IST distribution, SLA paradox chart, city CM comparison, 16-store density vs profitability scatter, daily trend, and refund linkage trap comparison.
3. **Customer Intelligence** — Night repeat rate, frequency segments (1x Trial to 8+ Power Owl), histogram, weekly new vs returning, city & experiment repeat, day/night overlap.
4. **Experiments** — Free-delivery A/B test with Welch t-test, 95% CI, SRM chi-square check, volume lift vs variable CM paradox, city lift, day spillover, and limitations.
5. **Decision Lab** — Interactive scenario simulator (delivery fee, discount, rider cost, night store cost, AOV uplift, order volume elasticity, refund drag toggle) with quick strategy presets and breakeven orders/store-night.
6. **Ask NightOwl AI** — OpenAI function-calling business analyst backed by **10 verified DuckDB tools**. Every answer structures **Verified Result / Supporting Evidence / Interpretation / Recommended Action / Data Limitations** with an expandable tool-evidence drawer. Includes a deterministic verified local router fallback when no `OPENAI_API_KEY` is provided.
7. **Data Quality & Methodology** — Full raw-to-clean audit, all 12 mandatory answers with exact DuckDB SQL queries, CSV/JSON exports, raw city spelling audit, and schema inventory.

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 2. (Optional) Configure OpenAI API key for live tool-calling LLM mode
Copy-Item .env.example .env
# Edit .env and set OPENAI_API_KEY=sk-...

# 3. Run the reproducible data pipeline (builds data/processed/* & data/database/nightowl.duckdb)
python -m src.cleaning.pipeline

# 4. Run automated validation tests (14 tests covering boundaries, pipeline, metrics, scenarios, AI tools)
pytest -v

# 5. Launch the interactive dashboard
streamlit run app.py
```

---

## Project Structure

```text
openai_nightowl_data_analytics_project/
├── app.py                     # Main Streamlit entrypoint
├── requirements.txt           # Python dependencies
├── .env.example               # OpenAI key template
├── README.md                  # Documentation
├── data/
│   ├── raw/                   # Untouched raw source datasets (v1.1)
│   ├── processed/             # Parquet tables, DQ summary, mandatory_answers.json
│   └── database/              # nightowl.duckdb analytical database
├── src/
│   ├── config.py              # Paths, business definitions, theme tokens
│   ├── ingestion/loader.py    # Raw loading & schema checks
│   ├── cleaning/pipeline.py   # Dedup, test removal, city norm, UTC→IST, refunds, store-night spine
│   ├── analytics/
│   │   ├── queries.py         # DuckDB SQL engine & all 12 mandatory answers
│   │   ├── experiment.py      # Free-delivery A/B test & statistical checks
│   │   ├── customers.py       # Segmentation & repeat behavior
│   │   └── scenarios.py       # Decision Lab simulator
│   ├── ai/
│   │   ├── tools.py           # 10 verified OpenAI function-calling tools
│   │   └── analyst.py         # OpenAI tool-calling analyst + local verified fallback
│   ├── visualization/charts.py# Dark-mode Plotly charts
│   └── dashboard/
│       ├── styles.py          # Midnight-navy + subtle orange CSS & KPI cards
│       └── pages.py           # All 7 dashboard pages
├── tests/
│   ├── test_boundaries.py     # IST night/day & launch boundary tests
│   ├── test_pipeline.py       # Dedup, zero-order store-nights, refund reconciliation
│   └── test_analytics.py      # All 12 mandatory metrics, financial consistency, AI tools
└── docs/
    ├── methodology.md         # Cleaning decisions & analytical definitions
    └── answers.md             # All 12 mandatory answers + exact DuckDB SQL
```

---

## Deployment (Streamlit Community Cloud)

1. Push code to GitHub (excluding `.env` and `.venv/`). Note: if deploying without `data/raw/` in Git, either include the dataset or switch to secure private storage/secrets; `app.py` automatically runs `run_pipeline()` on startup if `nightowl.duckdb` is absent.
2. Connect the repository in Streamlit Community Cloud, set main file to `app.py`.
3. Add `OPENAI_API_KEY` (and optional `OPENAI_MODEL = "gpt-4o-mini"`) in **App Settings → Secrets**.
