"""Tests for the subtopic list, without calling the API."""

import unittest
from unittest import mock

from openreview_scout.claude.subtopics import (
    Proposal,
    Subtopic,
    format_subtopics,
    parse_subtopics,
    propose,
    refine,
)
from tests.helpers import make_paper


class TextTest(unittest.TestCase):
    """The editable form of the list."""

    def test_round_trip_keeps_colons_in_descriptions(self):
        subtopics = [Subtopic("Scaling", "Size: rows and columns."), Subtopic("B", "")]
        self.assertEqual(parse_subtopics(format_subtopics(subtopics)), subtopics)

    def test_bad_lists_raise(self):
        for text in ("", ": no name", "A: x\na: y", "Other: rest", "year: y"):
            with self.assertRaises(ValueError, msg=text):
                parse_subtopics(text)


class RequestTest(unittest.TestCase):
    """What is sent and what is kept."""

    def setUp(self):
        reply = Proposal(
            subtopics=[
                {"name": "Scaling: large", "description": "Big\ntables."},
                {"name": "other", "description": "Rest."},
                {"name": "Theory", "description": ""},
            ]
        )
        patchers = [
            mock.patch("openreview_scout.claude.subtopics.make_client"),
            mock.patch(
                "openreview_scout.claude.subtopics.ask", return_value=(reply, "model")
            ),
        ]
        _, self.ask = (patcher.start() for patcher in patchers)
        for patcher in patchers:
            self.addCleanup(patcher.stop)

    def test_propose_sends_abstracts_and_cleans_names(self):
        result = propose("tables", [make_paper(abstract="We scale.")])
        self.assertEqual(
            result,
            [Subtopic("Scaling - large", "Big tables."), Subtopic("Theory", "")],
        )
        self.assertIn("We scale.", self.ask.call_args.args[2])

    def test_refine_sends_the_list_and_the_change(self):
        refine("tables", [make_paper()], [Subtopic("Old", "x")], "merge them")
        prompt = self.ask.call_args.args[2]
        self.assertIn("Old: x", prompt)
        self.assertIn("merge them", prompt)


if __name__ == "__main__":
    unittest.main()
