"""Fixed settings shared by the command line and the app."""

from pathlib import Path

VENUES = ["NeurIPS", "ICML", "ICLR"]
YEARS = [2024, 2025, 2026]

OPENREVIEW_URL = "https://api2.openreview.net"

# Every Claude task: keyword variants, subtopics and classification.
MODEL = "claude-haiku-5-5"
EFFORT = "medium"
API_MAX_RETRIES = 5
CLASSIFY_WORKERS = 4

# The sample check shows this many matched papers, picked by this seed.
SAMPLE_SIZE = 30
SAMPLE_SEED = 0

# Chart colours. Venues get distinct hues; years get one hue, darker is later.
VENUE_COLORS = {"NeurIPS": "#257de0", "ICML": "#f47230", "ICLR": "#00b894"}
YEAR_COLORS = {2024: "#84b9f3", 2025: "#257de0", 2026: "#1757ac"}

# The repository root: this file is src/openreview_scout/config.py.
ROOT = Path(__file__).resolve().parents[2]
CACHE_PATH = ROOT / "data" / "scout.db"
OUTPUT_PATH = ROOT / "outputs" / "results.xlsx"
