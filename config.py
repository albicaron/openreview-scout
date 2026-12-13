"""Fixed settings shared by the command line and the app."""

from pathlib import Path

VENUES = ["NeurIPS", "ICML", "ICLR"]
YEARS = [2024, 2025, 2026]

OPENREVIEW_URL = "https://api2.openreview.net"

# Keyword expansion, a one-off step where quality matters.
SONNET_MODEL = "claude-sonnet-5-5"

ROOT = Path(__file__).resolve().parent
CACHE_PATH = ROOT / "data" / "scout.db"
OUTPUT_PATH = ROOT / "outputs" / "results.xlsx"
