"""Tests for turning OpenReview notes into papers."""

import os
import unittest
from types import SimpleNamespace
from unittest import mock

from openreview_scout.papers.source import OpenReviewSource, parse_decision, to_paper


def make_note(**fields):
    """Build a stand-in API v2 note.

    Args:
        **fields: Content fields, wrapped as `{"value": x}`.

    Returns:
        SimpleNamespace: Object with `forum` and `content`.
    """
    content = {name: {"value": value} for name, value in fields.items()}
    return SimpleNamespace(forum="abc", content=content)


class ToPaperTest(unittest.TestCase):
    """Field conversion."""

    def test_empty_and_absent_fields_are_none(self):
        note = make_note(title="T", venue="ICML 2024 Oral", TLDR="", keywords=[])
        paper = to_paper(note, "ICML", 2024)
        self.assertEqual(paper.decision, "oral")
        self.assertIsNone(paper.tldr)
        self.assertIsNone(paper.keywords)
        self.assertIsNone(paper.primary_area)
        self.assertEqual(paper.forum_url, "https://openreview.net/forum?id=abc")

    def test_list_of_primary_areas_is_joined(self):
        note = make_note(
            title="T", venue="NeurIPS 2026 poster", primary_area=["theory", "vision"]
        )
        paper = to_paper(note, "NeurIPS", 2026)
        self.assertEqual(paper.primary_area, "theory; vision")

    def test_missing_title_raises(self):
        with self.assertRaises(ValueError):
            to_paper(make_note(venue="ICML 2024 Oral"), "ICML", 2024)


class ParseDecisionTest(unittest.TestCase):
    """Labels seen in the venue-years of the spike."""

    def test_known_labels(self):
        labels = {
            "ICML 2025 spotlightposter": "spotlight",
            "ICML 2025 poster": "poster",
            "ICML 2025 Spotlight": "spotlight",
        }
        for label, decision in labels.items():
            self.assertEqual(parse_decision(label, "ICML", 2025), decision)
        self.assertEqual(parse_decision("ICML 2026 regular", "ICML", 2026), "regular")

    def test_unknown_labels_raise(self):
        for label in (None, "ICML 2025 rejected", "ICLR 2025 oral", "oral"):
            with self.assertRaises(ValueError):
                parse_decision(label, "ICML", 2025)


class LoginTest(unittest.TestCase):
    """Missing credentials."""

    def test_fetch_without_credentials_raises(self):
        no_env = mock.patch.dict(os.environ, {}, clear=True)
        with no_env, self.assertRaises(RuntimeError):
            OpenReviewSource().fetch("ICLR", 2025)


if __name__ == "__main__":
    unittest.main()
