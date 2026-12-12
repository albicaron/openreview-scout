# openreview-scout

Find accepted papers on OpenReview that match a topic, save their metadata to a spreadsheet, and summarise the subtopics they cover.

**Status:** planning. No code yet.

## What it does

1. You pick a venue (NeurIPS, ICML, ICLR), a year (2024, 2025, 2026), and seed keywords.
2. Claude suggests light variants of your keywords. You approve the list.
3. It pulls the accepted papers from OpenReview and keeps those whose title or abstract match.
4. Claude proposes subtopics for the matched papers. You edit them briefly, then freeze the list.
5. Claude assigns each paper to a subtopic.
6. It writes an Excel workbook: a Papers sheet and an Aggregates sheet.

If a venue-year combination has no OpenReview data, the tool prints `combination not found` and skips it.

## Setup (planned)

```
export ANTHROPIC_API_KEY=your-key-here
pip install -r requirements.txt
streamlit run app.py
```

Keep your API key out of the repo. Put it in an environment variable or a `.env` file, and add `.env` to `.gitignore`.

## Notes

- Accepted status is whatever OpenReview records. The tool does not re-check it.
- Results are cached locally in SQLite, so re-runs are fast and the subtopic list is kept.
- Only OpenReview is supported for now. The design leaves room for other sources.

See `AGENTS.md` for the full build specification.
