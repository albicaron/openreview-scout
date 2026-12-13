"""Tests for the workbook contents."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from export import PAPER_COLUMNS, write_workbook
from match import VenueYearResult
from tests.helpers import make_paper


class WorkbookTest(unittest.TestCase):
    """Both sheets, read back from disk."""

    def write_and_read(self, results, keywords):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "out" / "results.xlsx"
        write_workbook(path, results, keywords, [], date(2026, 1, 2))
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
        self.assertEqual(settings["keywords"], "=x; y")
        self.assertEqual(settings["run date"], "2026-01-02")

    def test_no_venue_years_still_writes_both_sheets(self):
        book = self.write_and_read([], ["x"])
        self.assertEqual(book.sheetnames, ["Papers", "Aggregates"])


if __name__ == "__main__":
    unittest.main()
