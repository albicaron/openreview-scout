"""Command line: fetch, match and export accepted papers.

Run `python scout.py --help` for the options.
"""

import argparse
from datetime import date
from pathlib import Path

import config
from cache import Cache, clean_topic
from export import write_workbook
from match import VenueYearResult, drop_excluded, match_papers
from source import OpenReviewSource


def run(venue_years, keywords, exclusions, source, cache, refresh=False):
    """Collect the accepted and matched papers of each venue-year.

    A venue-year the source has no papers for is reported as
    `combination not found: <venue> <year>` and left out.

    Args:
        venue_years (list[tuple[str, int]]): `(venue, year)` pairs.
        keywords (list[str]): Phrases, any one of which selects a paper.
        exclusions (list[str]): Phrases, any one of which drops a paper.
        source: Object with `fetch(venue, year) -> list[Paper]`.
        cache (Cache): Read first, and updated after each fetch.
        refresh (bool): Fetch even if the venue-year is cached.

    Returns:
        list[VenueYearResult]: One entry per venue-year found, in input order.

    Raises:
        ValueError: If a keyword or exclusion contains no words.
        RuntimeError: If a fetch is needed and credentials are not set.
        openreview.OpenReviewException: If OpenReview rejects a request.
    """
    results = []
    for venue, year in venue_years:
        papers = None if refresh else cache.load(venue, year)
        if papers is None:
            papers = source.fetch(venue, year)
            if not papers:
                print(f"combination not found: {venue} {year}")
                continue
            cache.save(venue, year, papers)
        matched = match_papers(papers, keywords, exclusions)
        print(f"{venue} {year}: {len(matched)} of {len(papers)} accepted match")
        results.append(VenueYearResult(venue, year, papers, matched))
    return results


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
