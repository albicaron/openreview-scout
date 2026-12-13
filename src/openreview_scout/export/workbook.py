"""Write the Excel workbook."""

import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from openreview_scout.claude.subtopics import OTHER
from openreview_scout.papers.source import DECISIONS

PAPER_COLUMNS = [
    "venue",
    "year",
    "decision",
    "primary area",
    "title",
    "authors",
    "abstract",
    "keywords",
    "TL;DR",
    "forum URL",
    "subtopic",
    "tag model",
]
DECISION_NAMES = list(dict.fromkeys(DECISIONS.values()))


def clean(text):
    """Remove the control characters that Excel files cannot hold.

    Args:
        text (str | None): Cell text.

    Returns:
        str | None: The cleaned text, or `None` if `text` is `None`.
    """
    if text is None:
        return None
    return ILLEGAL_CHARACTERS_RE.sub("", text)


def papers_table(results, tags=None):
    """Build the Papers sheet: one row per matched paper.

    `subtopic` and `tag model` are empty for papers without a tag.

    Args:
        results (list[match.VenueYearResult]): One entry per venue-year.
        tags (dict[str, classify.Tag] | None): Paper id to tag.

    Returns:
        pandas.DataFrame: Columns `PAPER_COLUMNS`, venue-years in input order
        and titles sorted within each.
    """
    tags = tags or {}
    rows = []
    for result in results:
        for paper in sorted(result.matched, key=lambda p: (p.title.lower(), p.id)):
            tag = tags.get(paper.id)
            rows.append(
                {
                    "venue": paper.venue,
                    "year": paper.year,
                    "decision": paper.decision,
                    "primary area": clean(paper.primary_area),
                    "title": clean(paper.title),
                    "authors": clean("; ".join(paper.authors or [])) or None,
                    "abstract": clean(paper.abstract),
                    "keywords": clean("; ".join(paper.keywords or [])) or None,
                    "TL;DR": clean(paper.tldr),
                    "forum URL": paper.forum_url,
                    "subtopic": clean("; ".join(tag.subtopics)) if tag else None,
                    "tag model": tag.model if tag else None,
                }
            )
    return pd.DataFrame(rows, columns=PAPER_COLUMNS)


def counts_table(results):
    """Build the per venue-year counts of the Aggregates sheet.

    Args:
        results (list[match.VenueYearResult]): One entry per venue-year.

    Returns:
        pandas.DataFrame: One row per venue-year. `missing abstract` counts
        accepted papers, which can only be matched on their title.
    """
    rows = []
    for result in results:
        row = {
            "venue": result.venue,
            "year": result.year,
            "accepted": len(result.accepted),
            "matched": len(result.matched),
        }
        for decision in DECISION_NAMES:
            row[f"matched {decision}"] = sum(
                p.decision == decision for p in result.matched
            )
        row["missing abstract"] = sum(p.abstract is None for p in result.accepted)
        rows.append(row)
    return pd.DataFrame(rows)


def subtopic_counts(results, subtopics, tags):
    """Count matched papers by subtopic for each venue-year.

    A paper with two subtopics counts in both, so a row can add up to more than
    the venue-year's matches.

    Args:
        results (list[match.VenueYearResult]): One entry per venue-year.
        subtopics (list[subtopics.Subtopic]): The frozen list.
        tags (dict[str, classify.Tag]): Paper id to tag.

    Returns:
        pandas.DataFrame: Columns `venue`, `year`, one per subtopic, `Other`
        and `not classified`.
    """
    names = [s.name for s in subtopics] + [OTHER]
    rows = []
    for result in results:
        chosen = [tags[p.id].subtopics for p in result.matched if p.id in tags]
        row = {"venue": result.venue, "year": result.year}
        for name in names:
            row[name] = sum(name in entry for entry in chosen)
        row["not classified"] = len(result.matched) - len(chosen)
        rows.append(row)
    return pd.DataFrame(rows, columns=["venue", "year", *names, "not classified"])


def write_workbook(
    path,
    results,
    keywords,
    exclusions,
    run_date,
    topic="",
    subtopics=None,
    tags=None,
    excluded_count=0,
):
    """Write the Papers and Aggregates sheets, overwriting `path`.

    Args:
        path (pathlib.Path): `.xlsx` file. Its folder is created if needed.
        results (list[match.VenueYearResult]): One entry per venue-year.
        keywords (list[str]): Keywords used for matching.
        exclusions (list[str]): Excluded phrases.
        run_date (datetime.date): Date recorded in the workbook.
        topic (str): Topic name, empty if none.
        subtopics (list[subtopics.Subtopic] | None): The frozen list. Adds the
            subtopic counts and definitions when given.
        tags (dict[str, classify.Tag] | None): Paper id to tag.
        excluded_count (int): Matched papers the user removed as off topic.
    """
    settings = pd.DataFrame(
        {
            "setting": [
                "topic",
                "keywords",
                "exclusions",
                "papers excluded by hand",
                "run date",
            ],
            "value": [
                clean(topic),
                clean("; ".join(keywords)),
                clean("; ".join(exclusions)),
                excluded_count,
                run_date.isoformat(),
            ],
        }
    )
    blocks = [counts_table(results)]
    if subtopics:
        blocks.append(subtopic_counts(results, subtopics, tags or {}))
        definitions = [(s.name, clean(s.description)) for s in subtopics]
        blocks.append(
            pd.DataFrame(definitions, columns=["subtopic", "description"]),
        )
    blocks.append(settings)

    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        papers_table(results, tags).to_excel(writer, sheet_name="Papers", index=False)
        row = 0
        for block in blocks:
            block.to_excel(writer, sheet_name="Aggregates", index=False, startrow=row)
            # Header, rows and one blank line.
            row += len(block) + 2
        # openpyxl reads a leading "=" as a formula; this text is data.
        for sheet in writer.sheets.values():
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.data_type == "f":
                        cell.data_type = "s"
