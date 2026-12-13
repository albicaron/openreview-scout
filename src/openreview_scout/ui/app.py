"""Streamlit interface. See README.md for how to start it."""

import tempfile
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import altair as alt
import anthropic
import streamlit as st

from openreview_scout import config
from openreview_scout.claude.classify import classify
from openreview_scout.claude.expand import expand_keywords
from openreview_scout.claude.subtopics import (
    format_subtopics,
    parse_subtopics,
    propose,
    refine,
)
from openreview_scout.export.workbook import (
    counts_table,
    papers_table,
    subtopic_counts,
    write_workbook,
)
from openreview_scout.papers.collect import run
from openreview_scout.papers.match import VenueYearResult, drop_excluded, sample_papers
from openreview_scout.papers.source import OpenReviewSource
from openreview_scout.storage.cache import Cache, clean_topic

# What a Claude request can raise, shown to the user as a message.
CLAUDE_ERRORS = (RuntimeError, ValueError, anthropic.APIError)


@dataclass
class Search:
    """What one press of Run produced, kept across Streamlit reruns.

    Attributes:
        topic (str): Normalised topic name.
        keywords (list[str]): Keywords used.
        exclusions (list[str]): Excluded phrases.
        results (list[VenueYearResult]): One entry per venue-year found, before
            papers excluded by hand are removed.
        missing (list[tuple[str, int]]): Requested `(venue, year)` pairs that
            have no papers.
    """

    topic: str
    keywords: list[str]
    exclusions: list[str]
    results: list[VenueYearResult]
    missing: list[tuple[str, int]]


def open_cache():
    """Open the database for one block of work.

    Returns:
        contextlib.closing: Context manager that yields a `Cache` and closes it.
    """
    return closing(Cache(config.CACHE_PATH))


def parse_lines(text):
    """Split a text box into phrases.

    Args:
        text (str): One phrase per line.

    Returns:
        list[str]: The non-blank lines, without surrounding whitespace.
    """
    return [line.strip() for line in text.splitlines() if line.strip()]


def search(topic, venues, years, keywords, exclusions, refresh):
    """Collect and match the papers of every chosen venue and year.

    Args:
        topic (str): Normalised topic name.
        venues (list[str]): Venues from `config.VENUES`.
        years (list[int]): Years from `config.YEARS`.
        keywords (list[str]): Phrases, any one of which selects a paper.
        exclusions (list[str]): Phrases, any one of which drops a paper.
        refresh (bool): Download again even if cached.

    Returns:
        Search: The results.

    Raises:
        ValueError: If a keyword or exclusion contains no words.
        RuntimeError: If a download is needed and credentials are not set.
        openreview.OpenReviewException: If OpenReview rejects a request.
    """
    venue_years = [(venue, year) for venue in venues for year in years]
    with open_cache() as cache:
        results = run(
            venue_years, keywords, exclusions, OpenReviewSource(), cache, refresh
        )
    found = {(result.venue, result.year) for result in results}
    return Search(
        topic=topic,
        keywords=keywords,
        exclusions=exclusions,
        results=results,
        missing=[pair for pair in venue_years if pair not in found],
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
    except CLAUDE_ERRORS as error:
        st.session_state.notice = ("error", str(error))
        return
    st.session_state.keywords = "\n".join(phrases)
    added = len(phrases) - len(seeds)
    message = f"Variants added: {added}. Delete any you do not want, then press Run."
    st.session_state.notice = ("info", message)


def pop_ticked(prefix, paper_ids):
    """Read which checkboxes of a list are ticked, and untick them.

    Args:
        prefix (str): Start of the checkbox keys, `<prefix>:<paper id>`.
        paper_ids (list[str]): Ids of the papers listed.

    Returns:
        list[str]: Ids of the ticked papers.
    """
    return [i for i in paper_ids if st.session_state.pop(f"{prefix}:{i}", False)]


def exclude_ticked(topic, paper_ids):
    """Exclude the ticked papers of the sample. Button callback.

    Args:
        topic (str): Normalised topic name.
        paper_ids (list[str]): Ids of the papers in the sample.
    """
    with open_cache() as cache:
        cache.exclude(topic, pop_ticked("off", paper_ids))


def restore_ticked(topic, paper_ids):
    """Bring back the ticked papers of the excluded list. Button callback.

    Args:
        topic (str): Normalised topic name.
        paper_ids (list[str]): Ids of the excluded papers listed.
    """
    with open_cache() as cache:
        cache.restore(topic, pop_ticked("back", paper_ids))


def draft_subtopics(topic, papers):
    """Put Claude's proposed list in the draft box. Button callback.

    Args:
        topic (str): Normalised topic name.
        papers (list[source.Paper]): Matched papers.
    """
    try:
        with st.spinner("Claude is reading the abstracts."):
            proposal = propose(topic, papers)
    except CLAUDE_ERRORS as error:
        st.session_state.subtopic_error = str(error)
        return
    st.session_state[f"draft:{topic}"] = format_subtopics(proposal)


def refine_draft(topic, papers):
    """Let Claude change the draft as the user asked. Button callback.

    Args:
        topic (str): Normalised topic name.
        papers (list[source.Paper]): Matched papers.
    """
    request = st.session_state.request.strip()
    if not request:
        st.session_state.subtopic_error = "Say what Claude should change."
        return
    try:
        current = parse_subtopics(st.session_state[f"draft:{topic}"])
        with st.spinner("Claude is changing the list."):
            changed = refine(topic, papers, current, request)
    except CLAUDE_ERRORS as error:
        st.session_state.subtopic_error = str(error)
        return
    st.session_state[f"draft:{topic}"] = format_subtopics(changed)
    st.session_state.request = ""


def freeze_draft(topic):
    """Store the draft as the topic's list. Button callback.

    Args:
        topic (str): Normalised topic name.
    """
    try:
        subtopics = parse_subtopics(st.session_state[f"draft:{topic}"])
    except ValueError as error:
        st.session_state.subtopic_error = str(error)
        return
    with open_cache() as cache:
        cache.freeze(topic, subtopics)


def unfreeze(topic):
    """Reopen the list for editing and delete its tags. Button callback.

    Args:
        topic (str): Normalised topic name.
    """
    with open_cache() as cache:
        st.session_state[f"draft:{topic}"] = format_subtopics(
            cache.load_subtopics(topic)
        )
        cache.unfreeze(topic)


def classify_papers(topic, subtopics, papers):
    """Tag the papers, saving each tag as it arrives, then redraw the page.

    Args:
        topic (str): Normalised topic name.
        subtopics (list[subtopics.Subtopic]): The frozen list.
        papers (list[source.Paper]): Papers without a tag.
    """
    bar = st.progress(0.0, text="Classifying")
    failed = []
    try:
        with open_cache() as cache:
            tagged = classify(topic, subtopics, papers)
            for done, (paper, tag, reason) in enumerate(tagged, start=1):
                if tag is None:
                    failed.append(f"{paper.title} ({reason})")
                else:
                    cache.save_tag(topic, paper.id, tag)
                text = f"Classified {done} of {len(papers)}"
                bar.progress(done / len(papers), text=text)
    except CLAUDE_ERRORS as error:
        st.session_state.subtopic_error = str(error)
    else:
        if failed:
            st.session_state.subtopic_error = "Not classified: " + "; ".join(failed)
    st.rerun()


def show_sample(topic, papers, tags, excluded_papers):
    """Draw the sample check.

    Args:
        topic (str): Normalised topic name.
        papers (list[source.Paper]): Matched papers, without the excluded ones.
        tags (dict[str, classify.Tag]): Paper id to tag.
        excluded_papers (list[source.Paper]): Matched papers removed by hand.
    """
    sample = sample_papers(papers, config.SAMPLE_SIZE, config.SAMPLE_SEED)
    # The label stays fixed: a changing one would close the panel on each update.
    with st.expander("Sample check (optional)"):
        st.caption(
            f"{len(sample)} of {len(papers)} matched papers. Tick those that are "
            "off topic."
        )
        with st.form("sample"):
            for paper in sample:
                label = f"{paper.title} ({paper.venue} {paper.year})"
                if paper.id in tags:
                    label += f" · {', '.join(tags[paper.id].subtopics)}"
                st.checkbox(label, key=f"off:{paper.id}")
            st.form_submit_button(
                "Exclude ticked",
                on_click=exclude_ticked,
                args=(topic, [p.id for p in sample]),
            )
        if not excluded_papers:
            return
        st.markdown(f"**Excluded ({len(excluded_papers)})**")
        with st.form("excluded"):
            for paper in excluded_papers:
                label = f"{paper.title} ({paper.venue} {paper.year})"
                st.checkbox(label, key=f"back:{paper.id}")
            st.form_submit_button(
                "Restore ticked",
                on_click=restore_ticked,
                args=(topic, [p.id for p in excluded_papers]),
            )


def show_subtopics(topic, papers, subtopics, tags):
    """Draw the subtopic step: draft and freeze the list, then classify.

    Args:
        topic (str): Normalised topic name.
        papers (list[source.Paper]): Matched papers, without the excluded ones.
        subtopics (list[subtopics.Subtopic] | None): The frozen list, if any.
        tags (dict[str, classify.Tag]): Paper id to tag.
    """
    st.subheader("Subtopics")
    if "subtopic_error" in st.session_state:
        st.error(st.session_state.pop("subtopic_error"))

    if subtopics is None:
        st.button("Propose subtopics", on_click=draft_subtopics, args=(topic, papers))
        if f"draft:{topic}" not in st.session_state:
            return
        st.text_area(
            "One per line, as name: description. Edit freely.",
            key=f"draft:{topic}",
            height=250,
        )
        st.text_input("Or ask Claude to change the list", key="request")
        st.button("Refine", on_click=refine_draft, args=(topic, papers))
        st.button("Freeze list", type="primary", on_click=freeze_draft, args=(topic,))
        return

    st.markdown("\n".join(f"- **{s.name}**: {s.description}" for s in subtopics))
    untagged = [p for p in papers if p.id not in tags]
    if untagged and st.button(f"Classify {len(untagged)} papers", type="primary"):
        classify_papers(topic, subtopics, untagged)
    st.button("Unfreeze and delete this topic's tags", on_click=unfreeze, args=(topic,))


def subtopic_chart(table):
    """Draw one bar per subtopic and year, with the names written in full.

    `st.bar_chart` cuts long names off, so this uses Altair.

    Args:
        table (pandas.DataFrame): From `export.subtopic_counts`.

    Returns:
        altair.Chart: Horizontal grouped bars, summed over venues.
    """
    totals = table.drop(columns=["venue", "not classified"]).groupby("year").sum()
    bars = totals.reset_index().melt("year", var_name="subtopic", value_name="papers")
    years = sorted(config.YEAR_COLORS)
    colors = alt.Scale(domain=years, range=[config.YEAR_COLORS[y] for y in years])
    names = list(totals.columns)
    return (
        alt.Chart(bars)
        .mark_bar(cornerRadiusEnd=4)
        .encode(
            x=alt.X("papers:Q", axis=alt.Axis(format="d", tickMinStep=1)),
            y=alt.Y("subtopic:N", sort=names, title=None).axis(labelLimit=400),
            yOffset="year:N",
            color=alt.Color("year:N", scale=colors, legend=alt.Legend(orient="top")),
            tooltip=["subtopic", "year:N", "papers"],
        )
        .properties(height=alt.Step(10))
    )


def show_charts(results, subtopics, tags):
    """Draw matches per year and venue, and subtopics per year.

    Args:
        results (list[VenueYearResult]): Without the excluded papers.
        subtopics (list[subtopics.Subtopic] | None): The frozen list, if any.
        tags (dict[str, classify.Tag]): Paper id to tag.
    """
    st.subheader("Matched papers by year")
    counts = counts_table(results)
    by_venue = counts.pivot(index="year", columns="venue", values="matched")
    by_venue.index = by_venue.index.astype(str)
    st.bar_chart(
        by_venue,
        color=[config.VENUE_COLORS[venue] for venue in by_venue.columns],
        y_label="papers",
    )

    if not (subtopics and tags):
        return
    st.subheader("Subtopics by year")
    st.caption("A paper with two subtopics counts in both.")
    table = subtopic_counts(results, subtopics, tags)
    st.altair_chart(subtopic_chart(table))
    with st.expander("Subtopic counts by venue and year"):
        st.dataframe(table, hide_index=True)


def show_papers(papers):
    """Draw the table of matched papers.

    Args:
        papers (pandas.DataFrame): From `export.papers_table`.
    """
    papers = papers.drop(columns=["tag model"])
    first = ["venue", "year", "decision", "title", "forum URL", "subtopic"]
    st.dataframe(
        papers,
        hide_index=True,
        column_order=first + [name for name in papers if name not in first],
        column_config={
            "year": st.column_config.NumberColumn(format="%d"),
            "forum URL": st.column_config.LinkColumn("link", display_text="open"),
        },
    )


def workbook_bytes(found, results, subtopics, tags, excluded_count):
    """Build the workbook without touching the files in `outputs/`.

    Args:
        found (Search): The search shown.
        results (list[VenueYearResult]): Without the excluded papers.
        subtopics (list[subtopics.Subtopic] | None): The frozen list, if any.
        tags (dict[str, classify.Tag]): Paper id to tag.
        excluded_count (int): Papers removed by hand.

    Returns:
        bytes: The `.xlsx` file, dated today.
    """
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "results.xlsx"
        write_workbook(
            path,
            results,
            found.keywords,
            found.exclusions,
            date.today(),
            found.topic,
            subtopics,
            tags,
            excluded_count,
        )
        return path.read_bytes()


def show(found):
    """Draw everything below the form for one search.

    Args:
        found (Search): Output of `search`.
    """
    for venue, year in found.missing:
        st.warning(f"combination not found: {venue} {year}")
    if not found.results:
        return

    with open_cache() as cache:
        excluded = cache.load_excluded(found.topic)
        subtopics = cache.load_subtopics(found.topic)
        tags = cache.load_tags(found.topic)
    results = drop_excluded(found.results, excluded)
    papers = [p for r in results for p in r.matched]
    excluded_papers = [p for r in found.results for p in r.matched if p.id in excluded]

    st.subheader("Counts")
    st.dataframe(counts_table(results), hide_index=True)
    if papers or excluded_papers:
        show_sample(found.topic, papers, tags, excluded_papers)
    if papers:
        show_subtopics(found.topic, papers, subtopics, tags)
        show_charts(results, subtopics, tags)

    table = papers_table(results, tags)
    st.subheader(f"{len(table)} matched papers")
    st.caption(f"Keywords: {', '.join(found.keywords)}")
    show_papers(table)
    st.download_button(
        "Download Excel",
        workbook_bytes(found, results, subtopics, tags, len(excluded_papers)),
        file_name="results.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        on_click="ignore",
    )


def main():
    """Draw the page and run a search when Run is pressed."""
    st.set_page_config(page_title="openreview-scout", layout="wide")
    st.html(Path(__file__).with_name("style.css"))
    st.title("openreview-scout")

    with st.form("search", enter_to_submit=False):
        topic = clean_topic(
            st.text_input(
                "Topic name",
                key="topic",
                placeholder="tabular foundation models",
                help="Subtopics, tags and exclusions are saved under this name.",
            )
        )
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
        if not (topic and venues and years and keywords):
            st.error("Give a topic name, a venue, a year and a keyword.")
            return
        try:
            with st.spinner("Searching. The first download takes a minute or two."):
                st.session_state.found = search(
                    topic, venues, years, keywords, exclusions, refresh
                )
        except (RuntimeError, ValueError) as error:
            st.error(str(error))
            return

    if "found" in st.session_state:
        show(st.session_state.found)


if __name__ == "__main__":
    main()
