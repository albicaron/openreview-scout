"""Tests for the shared Claude call, without calling the API."""

import os
import unittest
from types import SimpleNamespace
from unittest import mock

from openreview_scout.claude.llm import ask, make_client


class AskTest(unittest.TestCase):
    """The request and its failures."""

    def setUp(self):
        self.client = mock.Mock()

    def reply(self, stop_reason):
        self.client.messages.parse.return_value = SimpleNamespace(
            stop_reason=stop_reason, parsed_output="reply", model="a-model"
        )

    def test_uses_haiku_at_medium_effort(self):
        self.reply("end_turn")
        self.assertEqual(ask(self.client, "i", "p", str), ("reply", "a-model"))
        request = self.client.messages.parse.call_args.kwargs
        self.assertEqual(request["model"], "claude-haiku-5-5")
        self.assertEqual(request["output_config"], {"effort": "medium"})

    def test_unfinished_reply_raises(self):
        self.reply("refusal")
        with self.assertRaises(RuntimeError):
            ask(self.client, "i", "p", str)

    def test_missing_key_raises(self):
        no_env = mock.patch.dict(os.environ, {}, clear=True)
        with no_env, self.assertRaises(RuntimeError):
            make_client()


if __name__ == "__main__":
    unittest.main()
