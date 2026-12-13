"""Tests for keyword expansion, without calling the API."""

import unittest
from unittest import mock

from openreview_scout.claude.expand import Variants, add_variants, expand_keywords


class AddVariantsTest(unittest.TestCase):
    """Which proposals are kept."""

    def test_drops_what_an_earlier_phrase_already_matches(self):
        phrases = add_variants(
            ["tabular foundation model"],
            [
                "Tabular-Foundation Models",
                "foundation model for tabular data",
                "Foundation Model for Tabular  Data",
            ],
        )
        self.assertEqual(
            phrases,
            ["tabular foundation model", "foundation model for tabular data"],
        )

    def test_keeps_the_singular_of_a_plural_seed(self):
        phrases = add_variants(["tabular models"], ["tabular model"])
        self.assertEqual(phrases, ["tabular models", "tabular model"])


class ExpandKeywordsTest(unittest.TestCase):
    """The request."""

    def test_returns_seeds_then_variants(self):
        reply = Variants(variants=["tab foundation model"])
        with (
            mock.patch("openreview_scout.claude.expand.make_client"),
            mock.patch(
                "openreview_scout.claude.expand.ask", return_value=(reply, "model")
            ) as ask,
        ):
            phrases = expand_keywords(["tabular foundation model"])
        self.assertEqual(phrases, ["tabular foundation model", "tab foundation model"])
        self.assertIn("tabular foundation model", ask.call_args.args[2])


if __name__ == "__main__":
    unittest.main()
