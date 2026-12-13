"""Tests for phrase matching."""

import unittest

from openreview_scout.papers.match import compile_phrase, match_papers, sample_papers
from tests.helpers import make_paper


class CompilePhraseTest(unittest.TestCase):
    """What one keyword matches."""

    def test_case_plural_hyphen_and_newline(self):
        pattern = compile_phrase("tabular foundation model")
        for text in (
            "Tabular Foundation Models",
            "tabular-foundation model",
            "a tabular\nfoundation  model.",
        ):
            self.assertTrue(pattern.search(text), text)

    def test_whole_words_only(self):
        self.assertFalse(compile_phrase("tab").search("a table"))
        self.assertFalse(compile_phrase("model").search("remodel"))

    def test_empty_phrase_raises(self):
        with self.assertRaises(ValueError):
            compile_phrase(" - ")


class MatchPapersTest(unittest.TestCase):
    """Keywords and exclusions over title and abstract."""

    def test_title_or_abstract_minus_exclusions(self):
        papers = [
            make_paper(id="title", title="TabPFN at scale"),
            make_paper(id="abstract", abstract="We extend TabPFN."),
            make_paper(id="excluded", abstract="TabPFN for images."),
            make_paper(id="other"),
            make_paper(id="no-abstract", abstract=None),
        ]
        matched = match_papers(papers, ["tabpfn"], ["images"])
        self.assertEqual([p.id for p in matched], ["title", "abstract"])


class SamplePapersTest(unittest.TestCase):
    """The sample check's choice."""

    def test_is_repeatable_and_replaces_only_the_removed_paper(self):
        papers = [make_paper(id=f"p{n}") for n in range(20)]
        sample = sample_papers(papers, 5, seed=0)
        self.assertEqual(sample, sample_papers(papers[::-1], 5, seed=0))
        without = [p for p in papers if p != sample[0]]
        self.assertEqual(sample_papers(without, 5, seed=0)[:4], sample[1:])


if __name__ == "__main__":
    unittest.main()
