"""Tests for the Streamlit app, with a stand-in source and a temporary cache."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

from openreview_scout import config
from openreview_scout.claude import classify, expand, subtopics
from openreview_scout.papers.source import OpenReviewSource
from tests.helpers import make_paper

APP = str(config.ROOT / "src" / "openreview_scout" / "ui" / "app.py")


def fake_fetch(source, venue, year):
    """Stand in for `OpenReviewSource.fetch`: only ICLR has a paper.

    Args:
        source (OpenReviewSource): Unused.
        venue (str): Venue name.
        year (int): Conference year.

    Returns:
        list[Paper]: Two TabPFN papers for ICLR, otherwise empty.
    """
    if venue != "ICLR":
        return []
    return [make_paper(title="TabPFN"), make_paper(id="p2", title="TabPFN two")]


def fake_classify(topic, chosen, papers):
    """Stand in for `classify.classify`: every paper gets the first subtopic.

    Args:
        topic (str): Unused.
        chosen (list[Subtopic]): The frozen list.
        papers (list[Paper]): Papers to tag.

    Yields:
        tuple: Paper, tag and no error.
    """
    for paper in papers:
        yield paper, classify.Tag([chosen[0].name], "a-model", "1"), None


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
        proposal = [subtopics.Subtopic("Scaling", "Bigger.")]
        self.patch(subtopics, "propose", mock.Mock(return_value=proposal))
        self.refine = mock.Mock(return_value=[subtopics.Subtopic("Size", "Big.")])
        self.patch(subtopics, "refine", self.refine)
        self.patch(classify, "classify", fake_classify)
        self.app = AppTest.from_file(APP, default_timeout=30).run()

    def patch(self, target, name, value):
        patcher = mock.patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def submit(self, keywords):
        venues, years = self.app.multiselect
        self.app.text_input(key="topic").input("Tables")
        venues.set_value(["ICLR", "ICML"])
        years.set_value([2025])
        self.app.text_area(key="keywords").input(keywords)
        self.press("Run")

    def press(self, label):
        next(b for b in self.app.button if b.label == label).click().run()

    def test_suggested_variants_fill_the_box_for_approval(self):
        self.suggest.return_value = ["tabpfn", "tab pfn"]
        self.app.text_area(key="keywords").input("tabpfn")
        self.press("Suggest variants")
        self.assertEqual(self.app.text_area(key="keywords").value, "tabpfn\ntab pfn")
        self.assertIn("Variants added: 1", self.app.info[0].value)
        self.assertEqual(len(self.app.dataframe), 0)

    def test_failed_suggestion_keeps_the_box_and_shows_why(self):
        self.suggest.side_effect = RuntimeError("Set ANTHROPIC_API_KEY")
        self.app.text_area(key="keywords").input("tabpfn")
        self.press("Suggest variants")
        self.assertEqual(self.app.text_area(key="keywords").value, "tabpfn")
        self.assertEqual([e.value for e in self.app.error], ["Set ANTHROPIC_API_KEY"])

    def test_results_and_missing_combination(self):
        self.submit("tabpfn\n\n")
        self.assertFalse(self.app.exception)
        self.assertEqual(
            [w.value for w in self.app.warning], ["combination not found: ICML 2025"]
        )
        self.assertEqual(list(self.table("matched")["matched"]), [2])
        self.assertEqual(len(self.table("title")), 2)

    def table(self, column):
        return next(t.value for t in self.app.dataframe if column in t.value)

    def test_propose_refine_freeze_classify_unfreeze(self):
        self.submit("tabpfn")
        self.press("Propose subtopics")
        draft = self.app.text_area(key="draft:tables")
        self.assertEqual(draft.value, "Scaling: Bigger.")

        self.app.text_input(key="request").input("rename it")
        self.press("Refine")
        self.assertEqual(self.app.text_area(key="draft:tables").value, "Size: Big.")

        self.press("Freeze list")
        self.press("Classify 2 papers")
        self.assertFalse(self.app.exception)
        self.assertEqual(list(self.table("title")["subtopic"]), ["Size", "Size"])
        self.assertEqual(list(self.table("Size")["Size"]), [2])
        self.assertNotIn("Classify 2 papers", [b.label for b in self.app.button])

        self.press("Unfreeze and delete this topic's tags")
        self.assertEqual(self.app.text_area(key="draft:tables").value, "Size: Big.")
        self.assertEqual(list(self.table("title")["subtopic"]), [None, None])

    def test_exclude_from_the_sample_and_restore(self):
        self.submit("tabpfn")
        self.app.checkbox(key="off:p2").check()
        self.press("Exclude ticked")
        self.assertEqual(list(self.table("title")["title"]), ["TabPFN"])
        self.assertEqual(list(self.table("matched")["matched"]), [1])

        self.app.checkbox(key="back:p2").check()
        self.press("Restore ticked")
        self.assertEqual(len(self.table("title")), 2)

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
