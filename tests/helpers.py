"""Test data shared by the test modules."""

from openreview_scout.papers.source import Paper


def make_paper(**fields):
    """Build a paper, overriding any default.

    Args:
        **fields: `Paper` attributes to set.

    Returns:
        Paper: An ICLR 2025 poster unless overridden.
    """
    defaults = {
        "id": "p1",
        "venue": "ICLR",
        "year": 2025,
        "decision": "poster",
        "title": "A title",
        "authors": ["Ann Author"],
        "abstract": "An abstract.",
        "keywords": None,
        "tldr": None,
        "primary_area": None,
    }
    return Paper(**(defaults | fields))
