"""Phrase matching on title and abstract."""

import re
from dataclasses import dataclass

from source import Paper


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
