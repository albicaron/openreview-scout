# openreview-scout: build spec

Find accepted papers on OpenReview that match a topic, save their metadata to a spreadsheet, and summarise the subtopics they cover. Reusable for any topic. The first topic is tabular foundation models.

## Pipeline

1. **Input:** venue, year, seed keywords.
2. **Expand keywords:** Claude (Sonnet) proposes light variants of the seeds, e.g. "Tab Foundation Model" → "Tabular Foundation Model(s)". The user approves the final list once.
3. **Scrape and match:** `openreview-py` pulls accepted papers for the venue-year. A local, case-insensitive phrase match on title and abstract keeps the matches. Exclusions are applied.
4. **Sample check (not a gate):** the UI shows about 30 random matched papers (title and assigned subtopic). The user marks false positives. These go into the exclusion list or prompt a keyword edit.
5. **Propose subtopics:** Claude (Sonnet) reads the matched abstracts and proposes a list of subtopics relative to the topic. The user edits briefly, can ask Claude to refine, then freezes the list.
6. **Classify:** Claude (Haiku) assigns each matched paper to one subtopic, or to more than one if clearly warranted. Each tag stores the model string and prompt version.
7. **Output:** Excel workbook (see below).

**One frozen subtopic list per topic run,** applied to every venue-year in that run, so counts are comparable across venues and years.

## Output: Excel workbook, two sheets

- **Papers**, one row per paper: venue, year, decision (oral / spotlight / poster, a minor field), primary area (where OpenReview provides it), title, authors, abstract, keywords, TL;DR, forum URL, subtopic, tag model.
- **Aggregates:** accepted total per venue-year; matched count; counts by subtopic per venue-year; counts by decision; papers with a missing abstract; keyword list used; run date.

## Models

- **Sonnet 5.5** (`claude-sonnet-5-5`) for keyword expansion and subtopic proposal. These are one-off steps where quality matters and volume is low.
- **Haiku 5.5** (`claude-haiku-5-5`) for per-paper classification. It is a simple task at high volume. Check its output against the sample check; move to Sonnet only if it looks wrong.
- The build session in Claude Code: Sonnet 5.5 is the default. Use Opus 5.5 if debugging gets hard.

## Decisions

- **Venues:** NeurIPS, ICML, ICLR (fixed list in config).
- **Years:** 2024, 2025, 2026 (fixed list in config). Invalid combinations print `combination not found: <venue> <year>` and are skipped.
- **Accepted status:** OpenReview's decision field. Keep oral, spotlight and poster. Drop rejected, withdrawn and desk-rejected papers.
- **Source:** OpenReview only, via `openreview-py`. Keep a source-adapter interface so other sources can be added.
- **Login:** OpenReview answers anonymous API requests with a bot challenge (HTTP 403, seen 2026-12-12), so the tool logs in with `OPENREVIEW_USERNAME` and `OPENREVIEW_PASSWORD`. Do not work around the challenge.
- **Storage:** SQLite cache. Re-runs use the cache unless forced. Tags and the frozen subtopic list persist.
- **UI:** single Streamlit file, `app.py`.
- **Stack:** Python, `openreview-py`, `anthropic`, `streamlit`, `pandas`, `openpyxl`.
- **Repo:** private GitHub repo `openreview-scout`.
- **Not in v1:** per-paper human confirmation; author affiliations (not reliably on accepted-paper records); other sources such as arXiv.
- **Time budget:** 2 to 4 hours.

## Claude API setup

- Create a key at console.anthropic.com.
- Set it as the environment variable `ANTHROPIC_API_KEY`. Never hard-code it.
- Add `.env` to `.gitignore`.
- `pip install anthropic`. Check current models and pricing at docs.claude.com.

## Build order

1. **Verification spike:** for each venue-year, fetch accepted papers and print the count and which fields exist (abstract, keywords, TL;DR, primary area, decision value). Record results here.
2. Scrape, match, SQLite cache.
3. Excel export, two sheets.
4. Streamlit UI: venue, year, keywords, run.
5. Keyword expansion (Sonnet) with approval.
6. Subtopic proposal (Sonnet) with edit and refine loop, then freeze.
7. Classification (Haiku) and the sample check.
8. Aggregates and simple charts.

## Constraints

- Simple, clean, readable code. Each module does one job. Minimal dependencies.
- Docs stay short. `README.md` explains how to run the tool. This file says what to build.
