"""Zippto NightOwl Intelligence — Main Streamlit Application."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from src import config
from src.cleaning.pipeline import build_duckdb_from_parquet, run_pipeline
from src.dashboard import explorer, pages
from src.dashboard.styles import inject_css

load_dotenv()

st.set_page_config(
    page_title="Zippto NightOwl Intelligence",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()


@st.cache_resource(show_spinner="Building NightOwl analytical database...")
def ensure_database_ready() -> bool:
    """Auto-build DuckDB database on fresh clones or Streamlit Community Cloud deploys."""
    if config.DB_PATH.exists() and config.DQ_SUMMARY_JSON.exists():
        return True
    if config.RAW_ORDERS_PATH.exists():
        run_pipeline()
        return True
    if config.DELIVERED_ORDERS_PARQUET.exists() and (config.PROCESSED_DIR / "stores.parquet").exists():
        build_duckdb_from_parquet()
        return True
    raise FileNotFoundError(
        "Dataset not found. Place raw files in data/raw/ or processed Parquets in data/processed/."
    )


ensure_database_ready()

NAV_ITEMS = [
    "Dashboard",
    "Overview",
    "Night Operations",
    "Customer Intelligence",
    "Experiments",
    "Decision Lab",
    "Ask NightOwl AI",
    "Data Quality & Methodology",
]

with st.sidebar:
    st.markdown(
        """
        <div class="brand-bar">
            <div class="brand-dot">N</div>
            <div>
                <div class="brand-title">Zippto NightOwl</div>
                <div class="brand-sub">Commerce Intelligence</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    page = st.radio("Navigation", NAV_ITEMS, label_visibility="collapsed")

    st.markdown("---")
    city_filter = st.selectbox(
        "City Filter",
        options=["All", *config.CANONICAL_CITIES],
        index=0,
        help="Applies across the Dashboard and analysis pages.",
    )
    hour_band_filter = st.selectbox(
        "Hour Band Filter",
        options=["All", "00–03 Night", "06–11 Morning", "12–17 Afternoon", "18–21 Evening", "22–23 Late Eve"],
        index=0,
        help="Applies to every Dashboard metric and the hour-band × city tables.",
    )
    week_range = st.slider(
        "Week Range (W1–W16)",
        min_value=1,
        max_value=16,
        value=(9, 16),
        help="W9–W16 = since NightOwl launch (28 Sep – 22 Nov 2026 IST).",
    )
    exp_group_filter = st.selectbox(
        "Experiment Group",
        options=["All", "control", "free_delivery"],
        index=0,
        help="Applies to every Dashboard metric and the hour-band × city tables.",
    )

    st.markdown("---")
    with st.expander("AI Analyst Settings", expanded=False):
        env_openai_present = bool(os.getenv("OPENAI_API_KEY", "").strip())
        env_groq_present = bool(os.getenv("GROQ_API_KEY", "").strip())
        env_hint = "Loaded from .env (Groq)" if (env_groq_present and not env_openai_present) else (
            "Loaded from .env (OpenAI)" if env_openai_present else "sk-... or gsk_..."
        )
        api_key_input = st.text_input(
            "API Key (OpenAI or Groq)",
            value="",
            type="password",
            placeholder=env_hint,
            help="Stored only in session memory. Auto-detects OpenAI (sk-...) and Groq (gsk_...).",
        )
        default_models = (
            ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b", "gpt-4o-mini", "gpt-4o"]
            if (env_groq_present and not env_openai_present)
            else ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]
        )
        model_choice = st.selectbox(
            "Model",
            options=default_models,
            index=0,
            help="Tip: qwen/qwen3.8-27b is fastest (~0.3s) for live demos on Groq; openai/gpt-oss-120b is deepest.",
        )

    st.markdown("---")
    st.caption(
        "Dataset: **Zippto Night Owl v1.1**  \n"
        "Window: **Aug 3 – Nov 22, 2026 (IST)**  \n"
        "Launch: **28 Sep 2026, 00:00 IST**  \n"
        "Engine: **DuckDB + OpenAI Tool Calling**"
    )

resolved_api_key = (
    api_key_input.strip()
    or os.getenv("OPENAI_API_KEY", "").strip()
    or os.getenv("GROQ_API_KEY", "").strip()
)

if page == "Dashboard":
    explorer.render_dashboard(city_filter, hour_band_filter, week_range, exp_group_filter)
elif page == "Overview":
    pages.render_overview(city_filter, hour_band_filter, week_range, exp_group_filter)
elif page == "Night Operations":
    pages.render_night_operations(city_filter, hour_band_filter, week_range, exp_group_filter)
elif page == "Customer Intelligence":
    pages.render_customer_intelligence(city_filter)
elif page == "Experiments":
    pages.render_experiments(city_filter)
elif page == "Decision Lab":
    pages.render_decision_lab(city_filter)
elif page == "Ask NightOwl AI":
    pages.render_ask_ai(resolved_api_key, model_choice)
elif page == "Data Quality & Methodology":
    pages.render_methodology()
