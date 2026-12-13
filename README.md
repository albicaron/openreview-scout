# openreview-scout

Find accepted papers on OpenReview that match a topic, save their metadata to a spreadsheet, and summarise the subtopics they cover.

**Status:** stage 1 of the build (verification spike). `spike.py` is the only script so far.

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
```

## Run

The verification spike prints what OpenReview holds for each venue-year:

```
set -a; source .env; set +a
python spike.py
```

Sample output of `python spike.py`:

```bash
# [...]
ICLR 2026
  venue values: {'ICLR 2026 Poster': 5127, 'ICLR 2026 Oral': 224}
  content fields: TLDR, _bibtex, abstract, authorids, authors, keywords, paperhash, pdf, primary_area, supplementary_material, title, venue, venueid
```

Tests: `python -m unittest`.

Later stages also need `ANTHROPIC_API_KEY`, set the same way.


## Notes

- Accepted status is whatever OpenReview records. The tool does not re-check it.
- Results are cached locally in SQLite, so re-runs are fast and the subtopic list is kept.
- Only OpenReview is supported for now. The design leaves room for other sources.

See `AGENTS.md` for the full build specification.
