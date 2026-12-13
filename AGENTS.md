# openreview-scout: build spec

Find accepted papers on OpenReview that match a topic, save their metadata to a spreadsheet, and summarise the subtopics they cover. Reusable for any topic. The first topic is tabular foundation models.

## Pipeline

1. **Input:** topic name, venue, year, seed keywords.
2. **Expand keywords (optional):** Claude proposes light variants of the seeds, e.g. "Tab Foundation Model" → "Tabular Foundation Model(s)". The user approves the final list once.
3. **Scrape and match:** `openreview-py` pulls accepted papers for the venue-year. A local, case-insensitive whole-phrase match on title and abstract keeps the matches (a plural `s` is allowed, hyphens count as spaces). Exclusions are applied.
4. **Sample check (not a gate):** the UI shows 30 matched papers, picked by a seed (title and assigned subtopic). The user marks false positives, which are excluded from the topic and can be restored, or edits the keywords. It works before and after classification.
5. **Propose subtopics:** Claude reads the matched abstracts and proposes a list of subtopics relative to the topic. The user edits briefly, can ask Claude to refine, then freezes the list.
6. **Classify:** Claude assigns each matched paper to one subtopic, or to more than one if clearly warranted. `Other` is always offered. Each tag stores the model string and prompt version.
7. **Output:** Excel workbook (see below).

**One frozen subtopic list per topic,** applied to every venue-year, so counts are comparable across venues and years. The list, tags and exclusions are saved under the topic name.

## Output: Excel workbook, two sheets

- **Papers**, one row per paper: venue, year, decision (oral / spotlight / poster / regular, a minor field), primary area (where OpenReview provides it), title, authors, abstract, keywords, TL;DR, forum URL, subtopic, tag model.
- **Aggregates:** accepted total per venue-year; matched count; counts by subtopic per venue-year; counts by decision; papers with a missing abstract; keyword list used; run date.

## Models

- **Haiku 5.5** (`claude-haiku-5-5`) at medium effort for every Claude task: keyword expansion, subtopic proposal and classification. Set in `src/openreview_scout/config.py`. Check its output against the sample check.
- The build session in Claude Code: Sonnet 5.5 is the default. Use Opus 5.5 if debugging gets hard.

## Decisions

- **Venues:** NeurIPS, ICML, ICLR (fixed list in config).
- **Years:** 2024, 2025, 2026 (fixed list in config). Invalid combinations print `combination not found: <venue> <year>` and are skipped.
- **Accepted status:** papers whose `venueid` is `<venue>.cc/<year>/Conference`, which leaves out rejected, withdrawn and desk-rejected papers. Main conference track only.
- **Decision:** the suffix of the `venue` label (oral, spotlight, poster, regular). `spotlightposter` (ICML 2025) is spotlight. ICML 2026 uses `regular` and spotlight only; `regular` is kept as is. An unknown label raises an error.
- **Source:** OpenReview only, via `openreview-py`. Keep a source-adapter interface so other sources can be added.
- **Login:** OpenReview answers anonymous API requests with a bot challenge (HTTP 403, seen 2026-12-12), so the tool logs in with `OPENREVIEW_USERNAME` and `OPENREVIEW_PASSWORD`. Do not work around the challenge.
- **Storage:** SQLite cache. Re-runs use the cache unless forced. Tags and the frozen subtopic list persist.
- **UI:** single Streamlit file, `src/openreview_scout/ui/app.py`, with its styling in `style.css`.
- **Stack:** Python, `openreview-py`, `anthropic`, `streamlit`, `pandas`, `openpyxl`, plus `pydantic` and `altair`, which those already install.
- **Repo:** public GitHub repo `openreview-scout`. No credentials, downloaded papers or workbooks are committed.
- **Layout:** package in `src/openreview_scout/`, one sub-package per job (see `README.md`).
- **Not in v1:** per-paper human confirmation; author affiliations (not reliably on accepted-paper records); other sources such as arXiv.
- **Time budget:** 2 to 4 hours.

## Claude API setup

- Create a key at console.anthropic.com.
- Set it as the environment variable `ANTHROPIC_API_KEY`. Never hard-code it.
- Add `.env` to `.gitignore`.
- `pip install anthropic`. Check current models and pricing at docs.claude.com.

## Build order

1. **Verification spike:** for each venue-year, fetch accepted papers and print the count and which fields exist (abstract, keywords, TL;DR, primary area, decision value). Record results here. **Done.**
2. Scrape, match, SQLite cache. **Done.**
3. Excel export, two sheets. **Done** (subtopic and tag model are empty until stage 7).
4. Streamlit UI: venue, year, keywords, run. **Done.**
5. Keyword expansion with approval. **Done.**
6. Subtopic proposal with edit and refine loop, then freeze. **Done.**
7. Classification and the sample check. **Done.**
8. Aggregates and simple charts. **Done.**

### Stage 1 results (2026-12-13)

Accepted papers per venue-year. All are on API v2 and all have abstracts.

| venue | 2024 | 2025 | 2026 | field gaps |
| --- | --- | --- | --- | --- |
| NeurIPS | 4035 | 5286 | 7895 | 2026 has no keywords; its primary area is a list of 1 to 4 |
| ICML | 2610 | 3257 | 6341 | 2024 has no keywords, TL;DR or primary area |
| ICLR | 2260 | 3703 | 5351 | |

Where TL;DR exists, only part of the papers fill it.

## Constraints

- Simple, clean, readable code. Each module does one job. Minimal dependencies.
- Docs stay short. `README.md` explains how to run the tool. This file says what to build.
