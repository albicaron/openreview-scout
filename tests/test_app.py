"""Tests for the Streamlit app, with a stand-in source and a temporary cache."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

import config
from source import OpenReviewSource
from tests.helpers import make_paper

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def fake_fetch(source, venue, year):
    """Stand in for `OpenReviewSource.fetch`: only ICLR has a paper.

    Args:
        source (OpenReviewSource): Unused.
        venue (str): Venue name.
        year (int): Conference year.

    Returns:
        list[Paper]: One TabPFN paper for ICLR, otherwise empty.
    """
    if venue != "ICLR":
        return []
    return [make_paper(title="TabPFN")]


class AppPageTest(unittest.TestCase):
    """Submitting the form."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.patch(config, "CACHE_PATH", Path(folder.name) / "cache.db")
        self.patch(OpenReviewSource, "fetch", fake_fetch)
        self.app = AppTest.from_file(APP, default_timeout=30).run()

    def patch(self, target, name, value):
        patcher = mock.patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def submit(self, keywords):
        venues, years = self.app.multiselect
        venues.set_value(["ICLR", "ICML"])
        years.set_value([2025])
        self.app.text_area[0].input(keywords)
        self.app.button[0].click().run()

    def test_results_and_missing_combination(self):
        self.submit("tabpfn\n\n")
        self.assertFalse(self.app.exception)
        self.assertEqual(
            [w.value for w in self.app.warning], ["combination not found: ICML 2025"]
        )
        counts, papers = (table.value for table in self.app.dataframe)
        self.assertEqual(list(counts["matched"]), [1])
        self.assertEqual(list(papers["title"]), ["TabPFN"])

    def test_no_keywords_shows_an_error(self):
        self.submit("  ")
        self.assertEqual(len(self.app.error), 1)
        self.assertEqual(len(self.app.dataframe), 0)

    def test_missing_credentials_show_an_error(self):
        def refuse(source, venue, year):
            raise RuntimeError("Set OPENREVIEW_USERNAME")

        self.patch(OpenReviewSource, "fetch", refuse)
        self.submit("tabpfn")
        self.assertFalse(self.app.exception)
        self.assertEqual([e.value for e in self.app.error], ["Set OPENREVIEW_USERNAME"])


if __name__ == "__main__":
    unittest.main()
