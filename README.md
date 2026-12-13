# openreview-scout

Find accepted papers on OpenReview that match a topic, save their metadata to a spreadsheet, and summarise the subtopics they cover.

**Status:** steps 1, 3 and 6 below work, in the app or from the command line. Step 2 is built in the app but has not yet run against the live API. Steps 4 and 5 are not built yet.

## What it does

1. You pick a venue (NeurIPS, ICML, ICLR), a year (2024, 2025, 2026), and seed keywords.
2. Claude suggests light variants of your keywords. You approve the list.
3. It pulls the accepted papers from OpenReview and keeps those whose title or abstract match.
4. Claude proposes subtopics for the matched papers. You edit them briefly, then freeze the list.
5. Claude assigns each paper to a subtopic.
6. It writes an Excel workbook: a "Papers" sheet and an "Aggregates" sheet.

If a venue-year combination has no OpenReview data, the tool prints `combination not found` and skips it.

## Setup

Tested with Python 3.13.

```
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

OpenReview rejects anonymous API requests, so you need an OpenReview account. Put your login in a `.env` file in the repo root (git ignores it):

```
OPENREVIEW_USERNAME='you@example.com'
OPENREVIEW_PASSWORD='your-password'
ANTHROPIC_API_KEY='your-key'
```

The key is only needed for keyword suggestions. Create it at console.anthropic.com; the account needs API credit, which a Claude subscription does not include.

## Run

The app, at http://localhost:8501:

```
set -a; source .env; set +a
streamlit run app.py
```

Choose venues and years and type one keyword per line. "Suggest variants" asks Claude for other wordings and adds them to the box; delete any you do not want. Press Run. It shows the counts and matched papers, with the workbook as a download. It only accepts connections from your own computer.

The same search from the command line, which uses your keywords exactly as typed:

```
set -a; source .env; set +a
python scout.py --venues NeurIPS ICML ICLR --years 2024 2025 2026 \
    --keywords "tabular foundation model" TabPFN
```

This writes `outputs/results.xlsx` (change it with `--out`). The workbook has two sheets:

- "Papers": one row per matched paper.
- "Aggregates": accepted, matched and decision counts per venue-year, papers with no abstract, the keywords and the run date.

A keyword matches whole words in the title or abstract, ignoring case. A plural `s` is allowed and hyphens count as spaces. `--exclude "some phrase"` drops papers that contain it.

Downloaded papers are cached in `data/scout.db`. Cached venue-years need no login; `--refresh` downloads them again.

Tests: `python -m unittest`.

## Notes

- Accepted status is whatever OpenReview records. The tool does not re-check it.
- Downloaded papers are cached locally, so re-runs are fast.
- Only OpenReview is supported for now. The design leaves room for other sources.

See `AGENTS.md` for the full build specification.
