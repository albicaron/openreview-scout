"""Fixed settings shared by the command line and the app."""

from pathlib import Path

VENUES = ["NeurIPS", "ICML", "ICLR"]
YEARS = [2024, 2025, 2026]

OPENREVIEW_URL = "https://api2.openreview.net"

ROOT = Path(__file__).resolve().parent
CACHE_PATH = ROOT / "data" / "scout.db"
OUTPUT_PATH = ROOT / "outputs" / "results.xlsx"
