"""SQLite storage: downloaded papers, and what the user decided per topic."""

import json
import sqlite3
from dataclasses import asdict

from openreview_scout.claude.classify import Tag
from openreview_scout.claude.subtopics import Subtopic
from openreview_scout.papers.source import Paper

SCHEMA = """
CREATE TABLE IF NOT EXISTS papers
    (id TEXT PRIMARY KEY, venue TEXT, year INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS topics (topic TEXT PRIMARY KEY, subtopics TEXT);
CREATE TABLE IF NOT EXISTS tags
    (topic TEXT, paper_id TEXT, data TEXT, PRIMARY KEY (topic, paper_id));
CREATE TABLE IF NOT EXISTS excluded
    (topic TEXT, paper_id TEXT, PRIMARY KEY (topic, paper_id));
"""


def clean_topic(name):
    """Normalise a topic name, so spacing and case do not split a topic.

    Args:
        name (str): As typed.

    Returns:
        str: Lower case with single spaces. Empty if `name` is blank.
    """
    return " ".join(name.split()).lower()


class Cache:
    """Papers by venue-year, and the frozen list, tags and exclusions by topic.

    A venue-year is cached once it has at least one paper stored. Refetching
    papers leaves the per-topic tables as they are.
    """

    def __init__(self, path):
        """Open the database, creating it and its folder if needed.

        Args:
            path (pathlib.Path): Database file.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.executescript(SCHEMA)

    def load(self, venue, year):
        """Read one venue-year.

        Args:
            venue (str): Venue name.
            year (int): Conference year.

        Returns:
            list[Paper] | None: The stored papers, or `None` if this
            venue-year is not cached.
        """
        rows = self.connection.execute(
            "SELECT data FROM papers WHERE venue = ? AND year = ?", (venue, year)
        ).fetchall()
        if not rows:
            return None
        return [Paper(**json.loads(data)) for (data,) in rows]

    def save(self, venue, year, papers):
        """Replace everything stored for one venue-year, in one transaction.

        Args:
            venue (str): Venue name.
            year (int): Conference year.
            papers (list[Paper]): All accepted papers of that venue-year.
        """
        rows = [(p.id, venue, year, json.dumps(asdict(p))) for p in papers]
        with self.connection:
            self.connection.execute(
                "DELETE FROM papers WHERE venue = ? AND year = ?", (venue, year)
            )
            self.connection.executemany("INSERT INTO papers VALUES (?, ?, ?, ?)", rows)

    def load_subtopics(self, topic):
        """Read a topic's frozen list.

        Args:
            topic (str): From `clean_topic`.

        Returns:
            list[Subtopic] | None: The list, or `None` if none is frozen.
        """
        row = self.connection.execute(
            "SELECT subtopics FROM topics WHERE topic = ?", (topic,)
        ).fetchone()
        if row is None:
            return None
        return [Subtopic(**entry) for entry in json.loads(row[0])]

    def freeze(self, topic, subtopics):
        """Store a topic's subtopic list.

        Args:
            topic (str): From `clean_topic`.
            subtopics (list[Subtopic]): The list.
        """
        data = json.dumps([asdict(s) for s in subtopics])
        with self.connection:
            self.connection.execute(
                "INSERT OR REPLACE INTO topics VALUES (?, ?)", (topic, data)
            )

    def unfreeze(self, topic):
        """Delete a topic's frozen list and the tags made with it.

        Args:
            topic (str): From `clean_topic`.
        """
        with self.connection:
            self.connection.execute("DELETE FROM topics WHERE topic = ?", (topic,))
            self.connection.execute("DELETE FROM tags WHERE topic = ?", (topic,))

    def load_tags(self, topic):
        """Read a topic's tags.

        Args:
            topic (str): From `clean_topic`.

        Returns:
            dict[str, Tag]: Paper id to tag, for the papers tagged so far.
        """
        rows = self.connection.execute(
            "SELECT paper_id, data FROM tags WHERE topic = ?", (topic,)
        )
        return {paper_id: Tag(**json.loads(data)) for paper_id, data in rows}

    def save_tag(self, topic, paper_id, tag):
        """Store one paper's tag.

        Args:
            topic (str): From `clean_topic`.
            paper_id (str): OpenReview forum id.
            tag (Tag): The tag.
        """
        with self.connection:
            self.connection.execute(
                "INSERT OR REPLACE INTO tags VALUES (?, ?, ?)",
                (topic, paper_id, json.dumps(asdict(tag))),
            )

    def load_excluded(self, topic):
        """Read the papers the user marked as off topic.

        Args:
            topic (str): From `clean_topic`.

        Returns:
            set[str]: Paper ids.
        """
        rows = self.connection.execute(
            "SELECT paper_id FROM excluded WHERE topic = ?", (topic,)
        )
        return {paper_id for (paper_id,) in rows}

    def exclude(self, topic, paper_ids):
        """Mark papers as off topic.

        Args:
            topic (str): From `clean_topic`.
            paper_ids (list[str]): Papers to exclude.
        """
        with self.connection:
            self.connection.executemany(
                "INSERT OR IGNORE INTO excluded VALUES (?, ?)",
                [(topic, paper_id) for paper_id in paper_ids],
            )

    def restore(self, topic, paper_ids):
        """Undo `exclude`.

        Args:
            topic (str): From `clean_topic`.
            paper_ids (list[str]): Papers to bring back.
        """
        with self.connection:
            self.connection.executemany(
                "DELETE FROM excluded WHERE topic = ? AND paper_id = ?",
                [(topic, paper_id) for paper_id in paper_ids],
            )

    def close(self):
        """Close the database."""
        self.connection.close()
