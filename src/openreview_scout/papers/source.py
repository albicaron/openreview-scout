"""Where papers come from.

A source is any object with `fetch(venue, year) -> list[Paper]`.
`OpenReviewSource` is the only one.
"""

import os
from dataclasses import dataclass

import openreview

from openreview_scout import config

# Suffix of OpenReview's `venue` label, lower-cased -> decision.
DECISIONS = {
    "oral": "oral",
    "spotlight": "spotlight",
    "spotlightposter": "spotlight",
    "poster": "poster",
    "regular": "regular",
}


@dataclass(frozen=True)
class Paper:
    """One accepted paper.

    Attributes:
        id (str): OpenReview forum id.
        venue (str): Venue name, one of `config.VENUES`.
        year (int): Conference year.
        decision (str): One of the values of `DECISIONS`.
        title (str): Paper title.
        authors (list[str] | None): Author names in order.
        abstract (str | None): Abstract.
        keywords (list[str] | None): Author keywords.
        tldr (str | None): One-line summary written by the authors.
        primary_area (str | None): Area chosen at submission. Several areas are
            joined with `; `.

    A field is `None` when OpenReview has no value for it.
    """

    id: str
    venue: str
    year: int
    decision: str
    title: str
    authors: list[str] | None
    abstract: str | None
    keywords: list[str] | None
    tldr: str | None
    primary_area: str | None

    @property
    def forum_url(self):
        """str: The paper's page on OpenReview."""
        return f"https://openreview.net/forum?id={self.id}"


def get_value(content, name):
    """Read one field from an API v2 note's content.

    Args:
        content (dict): Note content, with each field wrapped as `{"value": x}`.
        name (str): Content key.

    Returns:
        object: The field value, or `None` if it is absent or empty.
    """
    value = content.get(name, {}).get("value")
    if value in ("", []):
        return None
    return value


def parse_decision(label, venue, year):
    """Turn a `venue` label such as `ICML 2025 spotlightposter` into a decision.

    Args:
        label (str): The note's `venue` field.
        venue (str): Venue the note was fetched for.
        year (int): Year the note was fetched for.

    Returns:
        str: One of the values of `DECISIONS`.

    Raises:
        ValueError: If the label is not `<venue> <year> <known suffix>`.
    """
    prefix = f"{venue} {year} "
    suffix = (label or "").removeprefix(prefix).lower()
    if not (label or "").startswith(prefix) or suffix not in DECISIONS:
        raise ValueError(f"unknown venue label for {venue} {year}: {label!r}")
    return DECISIONS[suffix]


def join_areas(value):
    """Flatten `primary_area`, which NeurIPS 2026 stores as a list.

    Args:
        value (str | list[str] | None): The field as read from the note.

    Returns:
        str | None: The areas joined with `; `, or `None` if there are none.
    """
    if isinstance(value, list):
        return "; ".join(value)
    return value


def to_paper(note, venue, year):
    """Convert an accepted OpenReview note to a `Paper`.

    Args:
        note (openreview.api.Note): Note with `forum` and `content`.
        venue (str): Venue the note was fetched for.
        year (int): Year the note was fetched for.

    Returns:
        Paper: The paper.

    Raises:
        ValueError: If the note has no title or an unknown `venue` label.
    """
    content = note.content
    title = get_value(content, "title")
    if title is None:
        raise ValueError(f"note {note.forum} has no title")
    return Paper(
        id=note.forum,
        venue=venue,
        year=year,
        decision=parse_decision(get_value(content, "venue"), venue, year),
        title=title,
        authors=get_value(content, "authors"),
        abstract=get_value(content, "abstract"),
        keywords=get_value(content, "keywords"),
        tldr=get_value(content, "TLDR"),
        primary_area=join_areas(get_value(content, "primary_area")),
    )


class OpenReviewSource:
    """Accepted main-track papers from OpenReview.

    The login happens on the first fetch, so a run served entirely from the
    cache needs no credentials.
    """

    def __init__(self):
        """Create a source that has not logged in yet."""
        self._client = None

    def fetch(self, venue, year):
        """Download the accepted papers of one venue-year.

        Args:
            venue (str): One of `config.VENUES`.
            year (int): Conference year.

        Returns:
            list[Paper]: Accepted papers. Empty if OpenReview has none.

        Raises:
            RuntimeError: If the credential environment variables are not set.
            openreview.OpenReviewException: If OpenReview rejects a request.
            ValueError: If a note cannot be converted (see `to_paper`).
        """
        if self._client is None:
            self._client = self._login()
        venue_id = f"{venue}.cc/{year}/Conference"
        notes = self._client.get_all_notes(content={"venueid": venue_id})
        return [to_paper(note, venue, year) for note in notes]

    def _login(self):
        """Log in with the credentials in the environment.

        Returns:
            openreview.api.OpenReviewClient: A logged-in client.

        Raises:
            RuntimeError: If the credential environment variables are not set.
            openreview.OpenReviewException: If the login is rejected.
        """
        names = ("OPENREVIEW_USERNAME", "OPENREVIEW_PASSWORD")
        if not all(os.environ.get(name) for name in names):
            raise RuntimeError(f"Set {' and '.join(names)} (see README.md).")
        return openreview.api.OpenReviewClient(baseurl=config.OPENREVIEW_URL)
