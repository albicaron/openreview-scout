"""SQLite cache of the accepted papers, one set per venue-year."""

import json
import sqlite3
from dataclasses import asdict

from source import Paper


class Cache:
    """Accepted papers stored by venue-year.

    A venue-year is cached once it has at least one paper stored.
    """

    def __init__(self, path):
        """Open the database, creating it and its folder if needed.

        Args:
            path (pathlib.Path): Database file.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS papers "
            "(id TEXT PRIMARY KEY, venue TEXT, year INTEGER, data TEXT)"
        )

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

    def close(self):
        """Close the database."""
        self.connection.close()
