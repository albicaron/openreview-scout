"""Write the Excel workbook."""

import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from source import DECISIONS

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


def papers_table(results):
    """Build the Papers sheet: one row per matched paper.

    `subtopic` and `tag model` are empty until classification exists.

    Args:
        results (list[match.VenueYearResult]): One entry per venue-year.

    Returns:
        pandas.DataFrame: Columns `PAPER_COLUMNS`, venue-years in input order
        and titles sorted within each.
    """
    rows = []
    for result in results:
        for paper in sorted(result.matched, key=lambda p: (p.title.lower(), p.id)):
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


def write_workbook(path, results, keywords, exclusions, run_date):
    """Write the Papers and Aggregates sheets, overwriting `path`.

    Args:
        path (pathlib.Path): `.xlsx` file. Its folder is created if needed.
        results (list[match.VenueYearResult]): One entry per venue-year.
        keywords (list[str]): Keywords used for matching.
        exclusions (list[str]): Excluded phrases.
        run_date (datetime.date): Date recorded in the workbook.
    """
    settings = pd.DataFrame(
        {
            "setting": ["keywords", "exclusions", "run date"],
            "value": [
                clean("; ".join(keywords)),
                clean("; ".join(exclusions)),
                run_date.isoformat(),
            ],
        }
    )
    counts = counts_table(results)

    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        papers_table(results).to_excel(writer, sheet_name="Papers", index=False)
        counts.to_excel(writer, sheet_name="Aggregates", index=False)
        settings.to_excel(
            writer, sheet_name="Aggregates", index=False, startrow=len(counts) + 2
        )
        # openpyxl reads a leading "=" as a formula; this text is data.
        for sheet in writer.sheets.values():
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.data_type == "f":
                        cell.data_type = "s"
