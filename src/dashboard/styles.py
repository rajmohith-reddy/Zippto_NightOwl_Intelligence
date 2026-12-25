"""Custom dark-mode SaaS CSS and reusable HTML components for Zippto NightOwl."""

from __future__ import annotations

import streamlit as st

CUSTOM_CSS = """
<style>
    /* Global canvas */
    .stApp {
        background: radial-gradient(circle at 12% 0%, #131F38 0%, #0B1120 48%, #090E1A 100%);
        color: #F1F5F9;
        font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
    }

    /* Hide default Streamlit chrome clutter */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header[data-testid="stHeader"] {background: rgba(11, 17, 32, 0.72); backdrop-filter: blur(8px);}

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background: #0D1526;
        border-right: 1px solid #1E2C47;
    }
    section[data-testid="stSidebar"] .stRadio label {
        padding: 0.42rem 0.65rem;
        border-radius: 8px;
        transition: background 0.15s ease;
    }
    section[data-testid="stSidebar"] .stRadio label:hover {
        background: rgba(249, 115, 22, 0.10);
    }

    /* Main container padding */
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2.5rem;
        max-width: 1440px;
    }

    /* Brand header */
    .brand-bar {
        display: flex;
        align-items: center;
        gap: 0.65rem;
        padding: 0.35rem 0 0.85rem 0;
        border-bottom: 1px solid #1E2C47;
        margin-bottom: 0.9rem;
    }
    .brand-dot {
        width: 34px;
        height: 34px;
        border-radius: 9px;
        background: linear-gradient(135deg, #F97316 0%, #F59E0B 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        color: #0B1120;
        font-size: 16px;
        box-shadow: 0 0 18px rgba(249, 115, 22, 0.35);
    }
    .brand-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #F8FAFC;
        line-height: 1.1;
    }
    .brand-sub {
        font-size: 0.72rem;
        color: #94A3B8;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }

    /* Page Hero */
    .page-hero {
        margin-bottom: 1.25rem;
        padding-bottom: 0.75rem;
        border-bottom: 1px solid rgba(36, 50, 77, 0.75);
    }
    .page-eyebrow {
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #F97316;
        margin-bottom: 0.25rem;
    }
    .page-title {
        font-size: 1.85rem;
        font-weight: 750;
        color: #F8FAFC;
        margin: 0;
        line-height: 1.18;
    }
    .page-subtitle {
        font-size: 0.93rem;
        color: #94A3B8;
        margin-top: 0.3rem;
    }

    /* Financial KPI Cards */
    .kpi-card {
        background: linear-gradient(180deg, #162136 0%, #111A2C 100%);
        border: 1px solid #24324D;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        transition: border-color 0.15s ease, transform 0.15s ease;
        height: 100%;
    }
    .kpi-card:hover {
        border-color: rgba(249, 115, 22, 0.55);
        transform: translateY(-1px);
    }
    .kpi-label {
        font-size: 0.74rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94A3B8;
        margin-bottom: 0.4rem;
    }
    .kpi-value {
        font-size: 1.6rem;
        font-weight: 750;
        color: #F8FAFC;
        letter-spacing: -0.02em;
        line-height: 1.15;
    }
    .kpi-delta {
        font-size: 0.79rem;
        margin-top: 0.38rem;
        font-weight: 500;
        color: #94A3B8;
    }
    .kpi-pos { color: #10B981; }
    .kpi-neg { color: #F87171; }
    .kpi-warn { color: #FBBF24; }
    .kpi-accent { color: #FB923C; }

    /* Callout cards */
    .callout {
        background: rgba(21, 31, 51, 0.9);
        border: 1px solid #24324D;
        border-left: 3px solid #F97316;
        border-radius: 10px;
        padding: 0.85rem 1.05rem;
        margin-bottom: 0.75rem;
        font-size: 0.88rem;
        color: #E2E8F0;
        line-height: 1.5;
    }
    .callout-danger { border-left-color: #EF4444; background: rgba(127, 29, 29, 0.14); }
    .callout-success { border-left-color: #10B981; background: rgba(6, 78, 59, 0.16); }
    .callout-info { border-left-color: #38BDF8; background: rgba(12, 74, 110, 0.16); }
    .callout-title {
        font-weight: 700;
        color: #F8FAFC;
        margin-bottom: 0.2rem;
        font-size: 0.86rem;
    }

    /* Pill badge */
    .pill {
        display: inline-block;
        padding: 0.18rem 0.6rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        border: 1px solid #2B3B5A;
        background: #141E33;
        color: #CBD5E1;
        margin-right: 0.35rem;
    }
    .pill-orange { border-color: rgba(249,115,22,0.5); color: #FB923C; background: rgba(249,115,22,0.12); }
    .pill-green { border-color: rgba(16,185,129,0.5); color: #34D399; background: rgba(16,185,129,0.12); }
    .pill-red { border-color: rgba(239,68,68,0.5); color: #F87171; background: rgba(239,68,68,0.12); }

    /* Section heading */
    .section-head {
        font-size: 1.05rem;
        font-weight: 700;
        color: #F1F5F9;
        margin: 1.15rem 0 0.6rem 0;
    }

    /* Dataframes */
    div[data-testid="stDataFrame"] {
        border: 1px solid #24324D;
        border-radius: 10px;
        overflow: hidden;
    }

    /* Subtle dividers */
    hr { border-color: #1E2C47; }
</style>
"""


def inject_css() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_page_hero(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="page-hero">
            <div class="page-eyebrow">{eyebrow}</div>
            <h1 class="page-title">{title}</h1>
            <div class="page-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, delta: str = "", tone: str = "neutral") -> None:
    tone_class = {
        "pos": "kpi-pos",
        "neg": "kpi-neg",
        "warn": "kpi-warn",
        "accent": "kpi-accent",
    }.get(tone, "")
    delta_html = f'<div class="kpi-delta {tone_class}">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_callout(title: str, body: str, variant: str = "default") -> None:
    cls = {
        "danger": "callout callout-danger",
        "success": "callout callout-success",
        "info": "callout callout-info",
    }.get(variant, "callout")
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="callout-title">{title}</div>
            <div>{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def fmt_inr(val: float, decimals: int = 0) -> str:
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v/1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v/1e5:.2f} L"
    return f"{sign}₹{v:,.{decimals}f}"
