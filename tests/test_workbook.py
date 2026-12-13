"""Tests for the workbook contents."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from openreview_scout.claude.classify import Tag
from openreview_scout.claude.subtopics import Subtopic
from openreview_scout.export.workbook import PAPER_COLUMNS, write_workbook
from openreview_scout.papers.match import VenueYearResult
from tests.helpers import make_paper


class WorkbookTest(unittest.TestCase):
    """Both sheets, read back from disk."""

    def write_and_read(self, results, keywords, **topic_state):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "out" / "results.xlsx"
        write_workbook(path, results, keywords, [], date(2026, 1, 2), **topic_state)
        return load_workbook(path)

    def test_sheets_counts_and_unsafe_text(self):
        matched = make_paper(title="=1+1", abstract="bad\x00char", decision="oral")
        other = make_paper(id="p2", abstract=None)
        results = [VenueYearResult("ICLR", 2025, [matched, other], [matched])]
        book = self.write_and_read(results, ["=x", "y"])

        rows = list(book["Papers"].iter_rows(values_only=True))
        self.assertEqual(list(rows[0]), PAPER_COLUMNS)
        paper = dict(zip(rows[0], rows[1]))
        self.assertEqual(paper["title"], "=1+1")
        self.assertEqual(book["Papers"]["E2"].data_type, "s")
        self.assertEqual(paper["abstract"], "badchar")
        self.assertIsNone(paper["subtopic"])

        sheet = list(book["Aggregates"].iter_rows(values_only=True))
        counts = dict(zip(sheet[0], sheet[1]))
        self.assertEqual(counts["accepted"], 2)
        self.assertEqual(counts["matched"], 1)
        self.assertEqual(counts["matched oral"], 1)
        self.assertEqual(counts["missing abstract"], 1)
        settings = {row[0]: row[1] for row in sheet[3:]}
        self.assertEqual(settings["papers excluded by hand"], 0)
        self.assertEqual(settings["keywords"], "=x; y")
        self.assertEqual(settings["run date"], "2026-01-02")

    def test_subtopics_tags_and_counts(self):
        papers = [make_paper(), make_paper(id="p2", title="B")]
        book = self.write_and_read(
            [VenueYearResult("ICLR", 2025, papers, papers)],
            ["x"],
            topic="tables",
            subtopics=[Subtopic("Scaling", "Bigger."), Subtopic("Theory", "")],
            tags={"p1": Tag(["Scaling", "Theory"], "a-model", "1")},
            excluded_count=3,
        )
        rows = list(book["Papers"].iter_rows(values_only=True))
        by_title = {row[4]: dict(zip(rows[0], row)) for row in rows[1:]}
        self.assertEqual(by_title["A title"]["subtopic"], "Scaling; Theory")
        self.assertEqual(by_title["A title"]["tag model"], "a-model")
        self.assertIsNone(by_title["B"]["subtopic"])

        sheet = list(book["Aggregates"].iter_rows(values_only=True))
        header = next(i for i, row in enumerate(sheet) if "Scaling" in row[:3])
        counts = dict(zip(sheet[header], sheet[header + 1]))
        self.assertEqual(counts["Scaling"], 1)
        self.assertEqual(counts["Theory"], 1)
        self.assertEqual(counts["Other"], 0)
        self.assertEqual(counts["not classified"], 1)
        settings = {row[0]: row[1] for row in sheet if row[0]}
        self.assertEqual(settings["topic"], "tables")
        self.assertEqual(settings["papers excluded by hand"], 3)

    def test_no_venue_years_still_writes_both_sheets(self):
        book = self.write_and_read([], ["x"])
        self.assertEqual(book.sheetnames, ["Papers", "Aggregates"])


if __name__ == "__main__":
    unittest.main()
