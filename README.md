# openreview-scout

Find accepted papers on OpenReview that match a topic, save their metadata to a spreadsheet, and summarise the subtopics they cover.

## What it does

1. You name a topic, pick venues (NeurIPS, ICML, ICLR) and years (2024, 2025, 2026), and type keywords.
2. Optionally, Claude suggests variants of your keywords and you delete the ones you do not want.
3. It takes the accepted papers from OpenReview and keeps those whose title or abstract match.
4. You can check a sample and exclude off-topic papers.
5. Claude proposes subtopics. You edit or refine them, then freeze the list.
6. Claude assigns each paper to a subtopic.
7. You get counts and charts, and an Excel workbook with a "Papers" sheet and an "Aggregates" sheet.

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

The key is needed for keyword suggestions, subtopics and classification, which all use Claude Haiku 5.5. Create it at console.anthropic.com; the account needs API credit, which a Claude subscription does not include.

## Run

The app, at http://localhost:8501:

```
set -a; source .env; set +a
streamlit run app.py
```

The app only accepts connections from your own computer. In it:

1. Enter a topic name, choose venues and years, type one keyword per line and press Run. "Suggest variants" is optional.
2. Under "Sample check", tick off-topic papers and press "Exclude ticked". Excluded papers are listed there and can be restored.
3. Press "Propose subtopics". Edit the list (one `name: description` per line) or ask Claude to change it, then press "Freeze list".
4. Press "Classify". Each tag is saved as it arrives, so if a run stops, press it again for the rest.
5. Read the counts and charts, and download the workbook.

The frozen list, tags and exclusions are saved under the topic name. "Unfreeze" reopens the list and deletes the topic's tags. After a restart, type the same topic name and keywords and press Run to get them back.

The same search from the command line, which uses your keywords exactly as typed:

```
set -a; source .env; set +a
python scout.py --venues NeurIPS ICML ICLR --years 2024 2025 2026 \
    --keywords "tabular foundation model" TabPFN
```

This writes `outputs/results.xlsx` (change it with `--out`). Add `--topic "tabular foundation models"` to include that topic's saved subtopics, tags and exclusions. The command line never calls Claude. The workbook has two sheets:

- "Papers": one row per matched paper, with its subtopic and the model that chose it.
- "Aggregates": accepted, matched and decision counts per venue-year, papers with no abstract, subtopic counts and descriptions, the keywords and the run date.

A keyword matches whole words in the title or abstract, ignoring case. A plural `s` is allowed and hyphens count as spaces. `--exclude "some phrase"` drops papers that contain it.

Downloaded papers and topic choices are stored in `data/scout.db`. Cached venue-years need no login; `--refresh` downloads them again.

Tests: `python -m unittest`.

## Notes

- Accepted status is whatever OpenReview records. The tool does not re-check it.
- Downloaded papers are cached locally, so re-runs are fast.
- Only OpenReview is supported for now. The design leaves room for other sources.

See `AGENTS.md` for the full build specification.
