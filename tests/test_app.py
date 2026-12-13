"""Tests for the Streamlit app, with a stand-in source and a temporary cache."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

import config
import expand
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
        # Patched before the first render, which binds the button's callback.
        self.suggest = mock.Mock()
        self.patch(expand, "expand_keywords", self.suggest)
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
        self.press("Run")

    def press(self, label):
        next(b for b in self.app.button if b.label == label).click().run()

    def test_suggested_variants_fill_the_box_for_approval(self):
        self.suggest.return_value = ["tabpfn", "tab pfn"]
        self.app.text_area[0].input("tabpfn")
        self.press("Suggest variants")
        self.assertEqual(self.app.text_area[0].value, "tabpfn\ntab pfn")
        self.assertIn("Variants added: 1", self.app.info[0].value)
        self.assertEqual(len(self.app.dataframe), 0)

    def test_failed_suggestion_keeps_the_box_and_shows_why(self):
        self.suggest.side_effect = RuntimeError("Set ANTHROPIC_API_KEY")
        self.app.text_area[0].input("tabpfn")
        self.press("Suggest variants")
        self.assertEqual(self.app.text_area[0].value, "tabpfn")
        self.assertEqual([e.value for e in self.app.error], ["Set ANTHROPIC_API_KEY"])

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
