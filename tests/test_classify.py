"""Tests for classification, without calling the API."""

import unittest
from unittest import mock

import anthropic

from openreview_scout.claude.classify import (
    PROMPT_VERSION,
    Tag,
    classify,
    classify_paper,
)
from openreview_scout.claude.subtopics import Subtopic
from tests.helpers import make_paper

SUBTOPICS = [Subtopic("Scaling", "Bigger tables.")]


def fake_ask(client, instructions, prompt, reply_type):
    """Stand in for `llm.ask`; the paper's title says how to answer.

    Args:
        client: Unused.
        instructions (str): Unused.
        prompt (str): Paper text.
        reply_type (type[pydantic.BaseModel]): Shape of the reply.

    Returns:
        tuple: A reply choosing `Scaling` twice, and a model name.

    Raises:
        RuntimeError: For a paper titled `declined`.
    """
    if "Title: declined" in prompt:
        raise RuntimeError("Claude did not finish (refusal).")
    return reply_type(subtopics=["Scaling", "Scaling"]), "a-model"


class ClassifyTest(unittest.TestCase):
    """Tags, failures and the allowed names."""

    def setUp(self):
        for name, value in (("make_client", mock.Mock()), ("ask", fake_ask)):
            patcher = mock.patch(f"openreview_scout.claude.classify.{name}", value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_a_declined_paper_does_not_stop_the_others(self):
        papers = [make_paper(id="a", title="declined"), make_paper(id="b")]
        done = {p.id: (tag, why) for p, tag, why in classify("t", SUBTOPICS, papers)}
        self.assertEqual(done["b"], (Tag(["Scaling"], "a-model", PROMPT_VERSION), None))
        self.assertIsNone(done["a"][0])
        self.assertIn("refusal", done["a"][1])

    def test_an_api_failure_stops_the_run(self):
        error = anthropic.APIConnectionError(request=mock.Mock())
        failing = mock.patch("openreview_scout.claude.classify.ask", side_effect=error)
        with failing, self.assertRaises(anthropic.APIError):
            list(classify("t", SUBTOPICS, [make_paper()]))

    def test_reply_is_limited_to_the_list_and_other(self):
        with mock.patch("openreview_scout.claude.classify.ask") as ask:
            ask.return_value = (mock.Mock(subtopics=["Other"]), "m")
            classify_paper(None, "t", SUBTOPICS, make_paper())
        reply_type = ask.call_args.args[3]
        reply_type(subtopics=["Scaling", "Other"])
        with self.assertRaises(ValueError):
            reply_type(subtopics=["Invented"])


if __name__ == "__main__":
    unittest.main()
