# openreview-scout

Find the accepted NeurIPS, ICML and ICLR papers on a topic, group them into subtopics, and export them to Excel. It is a small app that runs on your own computer.

## How it works

1. Name a topic, choose venues and years (2024 to 2026), and type some keywords.
2. It downloads the accepted papers from [OpenReview](https://openreview.net) and keeps those whose title or abstract contain a keyword.
3. You can check a sample and remove papers that are off topic.
4. Claude proposes subtopics. You edit them, then freeze the list.
5. Claude assigns each paper to a subtopic.
6. You get counts, charts and an Excel workbook.

Optionally, Claude can also suggest other wordings of your keywords before you search.

## What you need

- Python 3.11 or newer (tested with 3.13). Check with `python3 --version`: the one that comes with macOS is older.
- A free [OpenReview account](https://openreview.net/signup). OpenReview rejects anonymous requests from scripts.
- For the Claude steps, an [Anthropic API key](https://console.anthropic.com) with some credit. A Claude subscription does not include API credit. Searching and exporting work without a key.

## Setup

On macOS or Linux (if `python3` is older than 3.11, use for example `python3.13` in the `venv` line):

```
git clone https://github.com/albicaron/openreview-scout.git
cd openreview-scout
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then put your own login and key in `.env`. Git ignores that file.

## Run the app

From the repository folder:

```
source .venv/bin/activate
set -a; source .env; set +a
streamlit run src/openreview_scout/ui/app.py
```

Open http://localhost:8501. The app only accepts connections from your own computer.

1. Enter a topic name and keywords (one per line), and press **Run**. The first run downloads the papers, which takes about a minute.
2. Optionally, open **Sample check**, tick off-topic papers and press **Exclude ticked**.
3. Press **Propose subtopics**. Edit the list (one `name: description` per line) or ask Claude to refine it, then press **Freeze list**.
4. Press **Classify**. If it stops part way, press it again to do the rest.
5. Download the workbook.

The subtopic list, tags and exclusions are saved under the topic name. To get them back later, enter the same topic name and keywords and press Run.

## Command line

The same search without the app. It never calls Claude.

```
openreview-scout --venues NeurIPS ICML ICLR --years 2024 2025 2026 \
    --keywords "tabular foundation model" TabPFN
```

This writes `outputs/results.xlsx`. Add `--topic "your topic"` to include the subtopics saved in the app, and see `openreview-scout --help` for the other options.

## Good to know

- A keyword matches whole words, ignoring case. A plural `s` is allowed and hyphens count as spaces.
- Only the main conference track is searched, not workshops or the NeurIPS Datasets and Benchmarks track.
- Matching is by keyword, so check the sample: a paper that only mentions your topic in passing also matches.
- Claude Haiku 5.5 does all the Claude steps. You pay Anthropic for what you use.
- If your OpenReview account uses two-factor authentication, the code is asked for in the terminal.

## Your data

Downloaded papers and your choices stay on your computer, in `data/`. Your OpenReview login is sent only to OpenReview. The Claude steps send your topic name, keywords, and the titles and abstracts of matched papers to Anthropic.

## Code layout

```
src/openreview_scout/
    papers/    download from OpenReview and match keywords
    claude/    keyword suggestions, subtopics, classification
    storage/   SQLite cache
    export/    Excel workbook
    ui/        Streamlit app and its styling
    cli.py     command line
    config.py  venues, years, model and other settings
tests/         run with: python -m unittest
```

`AGENTS.md` is the build specification the project was written from.
