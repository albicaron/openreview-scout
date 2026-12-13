"""Phrase matching on title and abstract."""

import hashlib
import re
from dataclasses import dataclass, replace

from openreview_scout.papers.source import Paper


@dataclass
class VenueYearResult:
    """The accepted and matched papers of one venue-year.

    Attributes:
        venue (str): Venue name.
        year (int): Conference year.
        accepted (list[Paper]): Every accepted paper.
        matched (list[Paper]): The accepted papers that match the topic.
    """

    venue: str
    year: int
    accepted: list[Paper]
    matched: list[Paper]


def compile_phrase(phrase):
    """Build the pattern for one keyword phrase.

    The pattern ignores case, matches whole words only, allows a plural `s` on
    the last word, and treats hyphens and runs of whitespace as one space.

    Args:
        phrase (str): One or more words.

    Returns:
        re.Pattern: The compiled pattern.

    Raises:
        ValueError: If the phrase contains no words.
    """
    words = [word for word in re.split(r"[\s-]+", phrase) if word]
    if not words:
        raise ValueError(f"empty keyword: {phrase!r}")
    body = r"[\s-]+".join(re.escape(word) for word in words)
    return re.compile(rf"(?<!\w){body}s?(?!\w)", re.IGNORECASE)


def match_papers(papers, keywords, exclusions):
    """Keep the papers that contain a keyword and no excluded phrase.

    Args:
        papers (list[Paper]): Papers to filter.
        keywords (list[str]): Phrases, any one of which selects a paper.
        exclusions (list[str]): Phrases, any one of which drops a paper.

    Returns:
        list[Paper]: Matching papers, in input order.

    Raises:
        ValueError: If a keyword or exclusion contains no words.
    """
    include = [compile_phrase(phrase) for phrase in keywords]
    exclude = [compile_phrase(phrase) for phrase in exclusions]

    def contains(paper, patterns):
        texts = (paper.title, paper.abstract or "")
        return any(pattern.search(text) for pattern in patterns for text in texts)

    return [p for p in papers if contains(p, include) and not contains(p, exclude)]


def drop_excluded(results, excluded):
    """Remove the papers the user marked as off topic from the matches.

    Args:
        results (list[VenueYearResult]): One entry per venue-year.
        excluded (set[str]): Paper ids.

    Returns:
        list[VenueYearResult]: Copies whose `matched` lacks those papers.
    """
    return [
        replace(r, matched=[p for p in r.matched if p.id not in excluded])
        for r in results
    ]


def sample_papers(papers, size, seed):
    """Pick papers for the sample check.

    The order depends only on the seed and each paper's id, so removing one
    paper from `papers` brings in exactly one new one.

    Args:
        papers (list[Paper]): Papers to pick from.
        size (int): How many to pick.
        seed (int): Changes which papers are picked.

    Returns:
        list[Paper]: At most `size` papers.
    """

    def rank(paper):
        return hashlib.sha256(f"{seed}:{paper.id}".encode()).digest()

    return sorted(papers, key=rank)[:size]
