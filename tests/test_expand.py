"""Tests for keyword expansion, without calling the API."""

import os
import unittest
from types import SimpleNamespace
from unittest import mock

from expand import Variants, add_variants, expand_keywords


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
    """The request and its failures."""

    def setUp(self):
        env = mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"})
        client = mock.patch("expand.anthropic.Anthropic")
        env.start()
        self.addCleanup(env.stop)
        self.parse = client.start().return_value.messages.parse
        self.addCleanup(client.stop)

    def reply(self, stop_reason, variants):
        self.parse.return_value = SimpleNamespace(
            stop_reason=stop_reason,
            parsed_output=Variants(variants=variants),
        )

    def test_returns_seeds_then_variants_from_sonnet(self):
        self.reply("end_turn", ["tab foundation model"])
        self.assertEqual(
            expand_keywords(["tabular foundation model"]),
            ["tabular foundation model", "tab foundation model"],
        )
        self.assertEqual(self.parse.call_args.kwargs["model"], "claude-sonnet-5-5")

    def test_unfinished_reply_raises(self):
        self.reply("refusal", [])
        with self.assertRaises(RuntimeError):
            expand_keywords(["x"])

    def test_missing_key_raises(self):
        del os.environ["ANTHROPIC_API_KEY"]
        with self.assertRaises(RuntimeError):
            expand_keywords(["x"])
        self.parse.assert_not_called()


if __name__ == "__main__":
    unittest.main()
