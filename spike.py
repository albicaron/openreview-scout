"""Verification spike: report what OpenReview holds for each venue-year.

Run `python spike.py` with OPENREVIEW_USERNAME and OPENREVIEW_PASSWORD set.
"""

import os
from collections import Counter

import openreview

import config

# Report column -> content keys that can hold that field.
FIELDS = {
    "abstract": ("abstract",),
    "keywords": ("keywords",),
    "TL;DR": ("TLDR", "TL;DR", "tldr"),
    "primary area": ("primary_area",),
}


def get_value(content, name):
    """Read one field from a note's content, for both API versions.

    Args:
        content (dict): Note content. API v2 wraps each field as
            `{"value": x}`; API v1 stores `x` directly.
        name (str): Content key.

    Returns:
        object: The field value, or `None` if the key is absent.
    """
    value = content.get(name)
    if isinstance(value, dict) and "value" in value:
        return value["value"]
    return value


def summarise(contents):
    """Count venue labels and filled fields over one venue-year.

    Args:
        contents (list[dict]): The `content` dict of each accepted note.

    Returns:
        dict: `count` (int), `venue_values` (Counter of the `venue` label),
        `filled` (dict of `FIELDS` column to number of notes with a non-empty
        value) and `field_names` (sorted list of every content key seen).
    """
    filled = {
        column: sum(
            any(get_value(content, key) not in (None, "", []) for key in keys)
            for content in contents
        )
        for column, keys in FIELDS.items()
    }
    return {
        "count": len(contents),
        "venue_values": Counter(get_value(c, "venue") for c in contents),
        "filled": filled,
        "field_names": sorted({key for c in contents for key in c}),
    }


def fetch_accepted(clients, venue_id):
    """Fetch a venue's accepted notes from the first API that has any.

    Args:
        clients (list[tuple[str, object]]): `(api_label, client)` pairs, tried
            in order. Each client has `get_all_notes(content=...)`.
        venue_id (str): For example `ICLR.cc/2025/Conference`.

    Returns:
        tuple[str | None, list]: The API label and its notes, or `(None, [])`
        if no API has notes for this venue id.

    Raises:
        openreview.OpenReviewException: If a request is rejected.
    """
    for label, client in clients:
        notes = client.get_all_notes(content={"venueid": venue_id})
        if notes:
            return label, notes
    return None, []


def connect():
    """Log in to OpenReview and return a client for each API version.

    Returns:
        list[tuple[str, object]]: `("v2", client)` then `("v1", client)`,
        sharing one login.

    Raises:
        SystemExit: If the credential environment variables are not set.
        openreview.OpenReviewException: If the login is rejected.
    """
    names = ("OPENREVIEW_USERNAME", "OPENREVIEW_PASSWORD")
    if not all(os.environ.get(name) for name in names):
        raise SystemExit(f"Set {' and '.join(names)} (see README.md).")
    v2 = openreview.api.OpenReviewClient(baseurl=config.OPENREVIEW_V2_URL)
    v1 = openreview.Client(baseurl=config.OPENREVIEW_V1_URL, token=v2.token)
    return [("v2", v2), ("v1", v1)]


def main():
    """Fetch every venue-year and print the field report as markdown."""
    clients = connect()
    rows = []
    details = []
    for venue in config.VENUES:
        for year in config.YEARS:
            api, notes = fetch_accepted(clients, f"{venue}.cc/{year}/Conference")
            if not notes:
                print(f"combination not found: {venue} {year}", flush=True)
                continue
            summary = summarise([note.content for note in notes])
            cells = [venue, year, api, summary["count"], *summary["filled"].values()]
            rows.append("| " + " | ".join(str(cell) for cell in cells) + " |")
            details.append(
                f"\n{venue} {year}\n"
                f"  venue values: {dict(summary['venue_values'].most_common())}\n"
                f"  content fields: {', '.join(summary['field_names'])}"
            )
            print(f"fetched {venue} {year}: {summary['count']}", flush=True)

    header = ["venue", "year", "API", "accepted", *FIELDS]
    print("\n| " + " | ".join(header) + " |")
    print("|" + " --- |" * len(header))
    print("\n".join(rows))
    print("\n".join(details))


if __name__ == "__main__":
    main()
