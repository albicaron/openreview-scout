"""Streamlit interface. Start it with `streamlit run app.py`."""

import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import anthropic
import streamlit as st

import config
from cache import Cache
from expand import expand_keywords
from export import counts_table, papers_table, write_workbook
from match import VenueYearResult
from scout import run
from source import OpenReviewSource


@dataclass
class Search:
    """What one press of Run produced, kept across Streamlit reruns.

    Attributes:
        keywords (list[str]): Keywords used.
        results (list[VenueYearResult]): One entry per venue-year found.
        missing (list[tuple[str, int]]): Requested `(venue, year)` pairs that
            have no papers.
        workbook (bytes): The `.xlsx` file for download.
    """

    keywords: list[str]
    results: list[VenueYearResult]
    missing: list[tuple[str, int]]
    workbook: bytes


def parse_lines(text):
    """Split a text box into phrases.

    Args:
        text (str): One phrase per line.

    Returns:
        list[str]: The non-blank lines, without surrounding whitespace.
    """
    return [line.strip() for line in text.splitlines() if line.strip()]


def workbook_bytes(results, keywords, exclusions):
    """Build the workbook without touching the files in `outputs/`.

    Args:
        results (list[VenueYearResult]): One entry per venue-year.
        keywords (list[str]): Keywords used.
        exclusions (list[str]): Excluded phrases.

    Returns:
        bytes: The `.xlsx` file, dated today.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "results.xlsx"
        write_workbook(path, results, keywords, exclusions, date.today())
        return path.read_bytes()


def search(venues, years, keywords, exclusions, refresh):
    """Collect and match the papers of every chosen venue and year.

    Args:
        venues (list[str]): Venues from `config.VENUES`.
        years (list[int]): Years from `config.YEARS`.
        keywords (list[str]): Phrases, any one of which selects a paper.
        exclusions (list[str]): Phrases, any one of which drops a paper.
        refresh (bool): Download again even if cached.

    Returns:
        Search: The results and the workbook.

    Raises:
        ValueError: If a keyword or exclusion contains no words.
        RuntimeError: If a download is needed and credentials are not set.
        openreview.OpenReviewException: If OpenReview rejects a request.
    """
    venue_years = [(venue, year) for venue in venues for year in years]
    cache = Cache(config.CACHE_PATH)
    try:
        results = run(
            venue_years, keywords, exclusions, OpenReviewSource(), cache, refresh
        )
    finally:
        cache.close()
    found = {(result.venue, result.year) for result in results}
    return Search(
        keywords=keywords,
        results=results,
        missing=[pair for pair in venue_years if pair not in found],
        workbook=workbook_bytes(results, keywords, exclusions),
    )


def show(found):
    """Draw the counts, the matched papers and the download button.

    Args:
        found (Search): Output of `search`.
    """
    for venue, year in found.missing:
        st.warning(f"combination not found: {venue} {year}")
    if not found.results:
        return

    st.subheader("Counts")
    st.dataframe(counts_table(found.results), hide_index=True)

    papers = papers_table(found.results).drop(columns=["subtopic", "tag model"])
    st.subheader(f"{len(papers)} matched papers")
    st.caption(f"Keywords: {', '.join(found.keywords)}")
    first = ["venue", "year", "decision", "title", "forum URL"]
    st.dataframe(
        papers,
        hide_index=True,
        column_order=first + [name for name in papers if name not in first],
        column_config={
            "year": st.column_config.NumberColumn(format="%d"),
            "forum URL": st.column_config.LinkColumn("link", display_text="open"),
        },
    )
    st.download_button(
        "Download Excel",
        found.workbook,
        file_name="results.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        on_click="ignore",
    )


def suggest_variants():
    """Add Claude's variants to the keyword box, for the user to edit.

    Runs as a button callback, so it can change the box before it is drawn. The
    outcome is left in `st.session_state.notice` as `(kind, message)`.
    """
    seeds = parse_lines(st.session_state.keywords)
    if not seeds:
        st.session_state.notice = ("error", "Type at least one keyword first.")
        return
    try:
        with st.spinner("Asking Claude for variants."):
            phrases = expand_keywords(seeds)
    except (RuntimeError, ValueError, anthropic.APIError) as error:
        st.session_state.notice = ("error", str(error))
        return
    st.session_state.keywords = "\n".join(phrases)
    added = len(phrases) - len(seeds)
    message = f"Variants added: {added}. Delete any you do not want, then press Run."
    st.session_state.notice = ("info", message)


def main():
    """Draw the page and run a search when Run is pressed."""
    st.set_page_config(page_title="openreview-scout", layout="wide")
    st.title("openreview-scout")

    with st.form("search", enter_to_submit=False):
        left, right = st.columns(2)
        venues = left.multiselect("Venues", config.VENUES, default=config.VENUES)
        years = right.multiselect("Years", config.YEARS, default=config.YEARS)
        keyword_box = st.text_area("Keywords, one per line", key="keywords")
        st.form_submit_button("Suggest variants", on_click=suggest_variants)
        if "notice" in st.session_state:
            kind, message = st.session_state.pop("notice")
            {"info": st.info, "error": st.error}[kind](message)
        exclusions = parse_lines(st.text_area("Exclude, one per line (optional)"))
        refresh = st.checkbox("Download again, ignoring the cache")
        submitted = st.form_submit_button("Run", type="primary")
    keywords = parse_lines(keyword_box)

    if submitted:
        # Drop the previous results so they are not shown next to an error.
        st.session_state.pop("found", None)
        if not (venues and years and keywords):
            st.error("Choose at least one venue, one year and one keyword.")
            return
        try:
            with st.spinner("Searching. The first download takes a minute or two."):
                st.session_state.found = search(
                    venues, years, keywords, exclusions, refresh
                )
        except (RuntimeError, ValueError) as error:
            st.error(str(error))
            return

    if "found" in st.session_state:
        show(st.session_state.found)


if __name__ == "__main__":
    main()
