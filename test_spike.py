"""Tests for the field summary and API fallback in spike.py."""

import unittest

from spike import fetch_accepted, summarise


class FakeClient:
    """Stand-in client that returns fixed notes for any query."""

    def __init__(self, notes):
        """Store the notes to return.

        Args:
            notes (list): Returned by every `get_all_notes` call.
        """
        self.notes = notes

    def get_all_notes(self, content):
        """Return the stored notes.

        Args:
            content (dict): Ignored query filter.

        Returns:
            list: The stored notes.
        """
        return self.notes


class SummariseTest(unittest.TestCase):
    """Field counts over v1 and v2 note content."""

    def test_v2_content_skips_empty_values(self):
        summary = summarise(
            [
                {"venue": {"value": "X oral"}, "TLDR": {"value": "short"}},
                {"venue": {"value": "X poster"}, "TLDR": {"value": ""}},
                {"venue": {"value": "X poster"}, "keywords": {"value": []}},
            ]
        )
        self.assertEqual(summary["count"], 3)
        self.assertEqual(summary["venue_values"], {"X oral": 1, "X poster": 2})
        self.assertEqual(summary["filled"]["TL;DR"], 1)
        self.assertEqual(summary["filled"]["keywords"], 0)
        self.assertEqual(summary["field_names"], ["TLDR", "keywords", "venue"])

    def test_v1_content_is_read_directly(self):
        summary = summarise([{"venue": "X poster", "abstract": "text"}])
        self.assertEqual(summary["venue_values"], {"X poster": 1})
        self.assertEqual(summary["filled"]["abstract"], 1)


class FetchAcceptedTest(unittest.TestCase):
    """Choice of API version."""

    def test_falls_back_to_the_second_api(self):
        clients = [("v2", FakeClient([])), ("v1", FakeClient(["note"]))]
        self.assertEqual(fetch_accepted(clients, "id"), ("v1", ["note"]))

    def test_returns_none_when_no_api_has_notes(self):
        clients = [("v2", FakeClient([])), ("v1", FakeClient([]))]
        self.assertEqual(fetch_accepted(clients, "id"), (None, []))


if __name__ == "__main__":
    unittest.main()
