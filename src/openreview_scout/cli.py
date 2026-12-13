"""Command line: fetch, match and export accepted papers.

Run `openreview-scout --help` for the options.
"""

import argparse
from datetime import date
from pathlib import Path

from openreview_scout import config
from openreview_scout.export.workbook import write_workbook
from openreview_scout.papers.collect import run
from openreview_scout.papers.match import drop_excluded
from openreview_scout.papers.source import OpenReviewSource
from openreview_scout.storage.cache import Cache, clean_topic


def parse_args(argv=None):
    """Read the command-line options.

    Args:
        argv (list[str] | None): Arguments without the program name. `None`
            reads `sys.argv`.

    Returns:
        argparse.Namespace: `venues`, `years`, `keywords`, `exclude`, `topic`,
        `out` (Path) and `refresh`.

    Raises:
        SystemExit: If an option is missing or not an allowed value.
    """
    parser = argparse.ArgumentParser(description="Find accepted papers on a topic.")
    parser.add_argument("--venues", nargs="+", required=True, choices=config.VENUES)
    parser.add_argument(
        "--years", nargs="+", required=True, type=int, choices=config.YEARS
    )
    parser.add_argument("--keywords", nargs="+", required=True, help="phrases to match")
    parser.add_argument("--exclude", nargs="+", default=[], help="phrases to drop")
    parser.add_argument(
        "--topic",
        default="",
        help="add the subtopics, tags and exclusions saved in the app",
    )
    parser.add_argument("--out", type=Path, default=config.OUTPUT_PATH)
    parser.add_argument(
        "--refresh", action="store_true", help="fetch again, ignoring the cache"
    )
    return parser.parse_args(argv)


def main():
    """Run from the command line and write the workbook.

    Raises:
        SystemExit: On bad options or missing credentials.
    """
    args = parse_args()
    venue_years = [(venue, year) for venue in args.venues for year in args.years]
    topic = clean_topic(args.topic)
    cache = Cache(config.CACHE_PATH)
    try:
        results = run(
            venue_years,
            args.keywords,
            args.exclude,
            OpenReviewSource(),
            cache,
            args.refresh,
        )
        excluded = cache.load_excluded(topic)
        subtopics = cache.load_subtopics(topic)
        tags = cache.load_tags(topic)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
    finally:
        cache.close()
    if topic and subtopics is None:
        print(f"no frozen subtopic list saved for topic: {topic}")
    kept = drop_excluded(results, excluded)
    removed = sum(len(r.matched) for r in results) - sum(len(r.matched) for r in kept)
    write_workbook(
        args.out,
        kept,
        args.keywords,
        args.exclude,
        date.today(),
        topic,
        subtopics,
        tags,
        removed,
    )
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
