"""Central configuration and business definitions for Zippto NightOwl Intelligence."""

from __future__ import annotations

from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
DATABASE_DIR = DATA_DIR / "database"
DB_PATH = DATABASE_DIR / "nightowl.duckdb"
DOCS_DIR = PROJECT_ROOT / "docs"

# Raw source files (never modified)
RAW_ORDERS_PATH = RAW_DIR / "orders.csv"
RAW_CUSTOMERS_PATH = RAW_DIR / "customers.csv"
RAW_STORES_PATH = RAW_DIR / "stores.csv"
RAW_RIDERS_PATH = RAW_DIR / "riders.csv"
RAW_EXPERIMENT_PATH = RAW_DIR / "experiment_assignment.csv"
RAW_COST_SHEET_PATH = RAW_DIR / "cost_sheet.json"
RAW_RIDER_COST_PATH = RAW_DIR / "cost_rider_by_hour.csv"

# Processed artifacts
CLEAN_ORDERS_PARQUET = PROCESSED_DIR / "orders_clean.parquet"
DELIVERED_ORDERS_PARQUET = PROCESSED_DIR / "delivered_orders.parquet"
REFUNDS_PARQUET = PROCESSED_DIR / "refunds.parquet"
CANCELLED_ORDERS_PARQUET = PROCESSED_DIR / "cancelled_orders.parquet"
STORE_NIGHTS_PARQUET = PROCESSED_DIR / "store_nights.parquet"
EXPERIMENT_PARQUET = PROCESSED_DIR / "experiment_users.parquet"
DQ_SUMMARY_JSON = PROCESSED_DIR / "data_quality_summary.json"
MANDATORY_ANSWERS_JSON = PROCESSED_DIR / "mandatory_answers.json"

# Business definitions (exact specification)
TIMEZONE_IST = "Asia/Kolkata"
LAUNCH_DATE_IST_STR = "2026-09-28 00:00:00"
NIGHT_START_HOUR = 0   # 00:00 IST inclusive
NIGHT_END_HOUR = 4     # 04:00 IST exclusive (hours 0, 1, 2, 3)

# Canonical city mapping (handles spelling/case/abbreviation inconsistencies)
CITY_CANONICAL_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES: tuple[str, ...] = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")

# LLM defaults (OpenAI or Groq OpenAI-compatible)
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

# UI theme palette (Midnight navy + subtle orange)
THEME = {
    "bg_primary": "#0B1120",
    "bg_secondary": "#111827",
    "bg_card": "#151F33",
    "bg_card_hover": "#1B2842",
    "border": "#24324D",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent_orange": "#F97316",
    "accent_amber": "#F59E0B",
    "accent_blue": "#38BDF8",
    "accent_indigo": "#818CF8",
    "positive": "#10B981",
    "negative": "#EF4444",
    "warning": "#F59E0B",
    "night_color": "#F97316",
    "day_color": "#38BDF8",
}

CITY_COLORS: dict[str, str] = {
    "Bengaluru": "#38BDF8",
    "Mumbai": "#F97316",
    "Gurugram": "#A78BFA",
    "Hyderabad": "#F43F5E",
}
