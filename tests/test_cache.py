"""Tests for the per-topic storage."""

import tempfile
import unittest
from pathlib import Path

from openreview_scout.claude.classify import Tag
from openreview_scout.claude.subtopics import Subtopic
from openreview_scout.storage.cache import Cache, clean_topic
from tests.helpers import make_paper


class TopicStorageTest(unittest.TestCase):
    """Frozen list, tags and exclusions."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Cache(Path(folder.name) / "cache.db")
        self.addCleanup(self.cache.close)
        self.subtopics = [Subtopic("Scaling", "Bigger.")]
        self.tag = Tag(["Scaling"], "a-model", "1")
        self.cache.freeze("t", self.subtopics)
        self.cache.save_tag("t", "p1", self.tag)

    def test_state_is_per_topic_and_survives_a_refetch(self):
        self.cache.save("ICLR", 2025, [make_paper()])
        self.cache.save("ICLR", 2025, [make_paper(id="p9")])
        self.assertEqual(self.cache.load_subtopics("t"), self.subtopics)
        self.assertEqual(self.cache.load_tags("t"), {"p1": self.tag})
        self.assertIsNone(self.cache.load_subtopics("u"))
        self.assertEqual(self.cache.load_tags("u"), {})

    def test_unfreeze_deletes_the_list_and_tags(self):
        self.cache.unfreeze("t")
        self.assertIsNone(self.cache.load_subtopics("t"))
        self.assertEqual(self.cache.load_tags("t"), {})

    def test_exclude_and_restore(self):
        self.cache.exclude("t", ["p1", "p2"])
        self.cache.exclude("t", ["p1"])
        self.cache.restore("t", ["p2"])
        self.assertEqual(self.cache.load_excluded("t"), {"p1"})

    def test_topic_names_ignore_case_and_spacing(self):
        self.assertEqual(clean_topic("  Tabular   Models "), "tabular models")


if __name__ == "__main__":
    unittest.main()
