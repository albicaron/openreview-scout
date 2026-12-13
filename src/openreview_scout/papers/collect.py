"""Gather the accepted and matched papers of several venue-years."""

from openreview_scout.papers.match import VenueYearResult, match_papers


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
