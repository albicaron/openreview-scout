"""Tests for the paper cache and the run function, with a stand-in source."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from openreview_scout.papers.collect import run
from openreview_scout.storage.cache import Cache
from tests.helpers import make_paper


class FakeSource:
    """Source that serves fixed papers and records what was asked for."""

    def __init__(self, papers):
        """Store the papers to serve.

        Args:
            papers (dict): `(venue, year)` to list of `Paper`.
        """
        self.papers = papers
        self.calls = []

    def fetch(self, venue, year):
        """Return the stored papers of a venue-year.

        Args:
            venue (str): Venue name.
            year (int): Conference year.

        Returns:
            list[Paper]: The stored papers, empty if none.
        """
        self.calls.append((venue, year))
        return self.papers.get((venue, year), [])


class RunTest(unittest.TestCase):
    """Caching, refresh and missing combinations."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Cache(Path(folder.name) / "sub" / "cache.db")
        self.addCleanup(self.cache.close)
        self.paper = make_paper(title="TabPFN", keywords=["tables"])
        self.source = FakeSource({("ICLR", 2025): [self.paper]})

    def run_quietly(self, venue_years, refresh=False):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            results = run(venue_years, ["tabpfn"], [], self.source, self.cache, refresh)
        return results, output.getvalue()

    def test_second_run_reads_the_cache(self):
        self.run_quietly([("ICLR", 2025)])
        results, _ = self.run_quietly([("ICLR", 2025)])
        self.assertEqual(results[0].matched, [self.paper])
        self.assertEqual(len(self.source.calls), 1)

    def test_refresh_replaces_the_cached_papers(self):
        self.run_quietly([("ICLR", 2025)])
        self.source.papers[("ICLR", 2025)] = [make_paper(id="p2")]
        self.run_quietly([("ICLR", 2025)], refresh=True)
        self.assertEqual([p.id for p in self.cache.load("ICLR", 2025)], ["p2"])

    def test_missing_combination_is_reported_and_not_cached(self):
        results, output = self.run_quietly([("ICML", 2026)])
        self.assertEqual(results, [])
        self.assertIn("combination not found: ICML 2026", output)
        self.assertIsNone(self.cache.load("ICML", 2026))


if __name__ == "__main__":
    unittest.main()
