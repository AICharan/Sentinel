"""Global configuration for Sentinel."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "sentinel.db"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
MODEL = os.getenv("SENTINEL_MODEL", "gpt-4.1")

# Pricing (USD per 1K tokens) — approximate GPT-4.1 pricing for the cost meter.
PRICE_INPUT_PER_1K = 0.002
PRICE_OUTPUT_PER_1K = 0.008

# Agent execution limits
MAX_AGENT_TURNS = 12
MAX_TOKENS_PER_CALL = 4096
MAX_QUERY_ROWS = 100

# Seed data knobs
N_CUSTOMERS = 5_000
N_ACCOUNTS = 8_000
N_TRANSACTIONS = 200_000
N_MERCHANTS = 500
DAYS_OF_HISTORY = 30
CURRENCY_MIX = {"USD": 0.80, "EUR": 0.15, "GBP": 0.05}
