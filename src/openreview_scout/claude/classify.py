"""Assign each matched paper to the frozen subtopics with Claude."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Literal

from pydantic import create_model

from openreview_scout import config
from openreview_scout.claude.llm import ask, make_client
from openreview_scout.claude.subtopics import OTHER, format_subtopics, paper_text

# Change this when the instructions change, so tags record which one made them.
PROMPT_VERSION = "1"

INSTRUCTIONS = (
    "Assign the paper to subtopics of the topic. Choose the one that fits best. "
    "Add a second only if the paper clearly contributes to both. Use "
    f"'{OTHER}' on its own if none fits, including when the paper is off topic."
)


@dataclass(frozen=True)
class Tag:
    """The subtopics of one paper.

    Attributes:
        subtopics (list[str]): Names, best fit first.
        model (str): Model that chose them.
        prompt_version (str): `PROMPT_VERSION` at the time.
    """

    subtopics: list[str]
    model: str
    prompt_version: str


def classify_paper(client, topic, subtopics, paper):
    """Tag one paper.

    Args:
        client (anthropic.Anthropic): From `llm.make_client`.
        topic (str): The research topic.
        subtopics (list[subtopics.Subtopic]): The frozen list.
        paper (source.Paper): The paper.

    Returns:
        Tag: One or more names from the list, or `Other`.

    Raises:
        RuntimeError: If Claude does not finish or picks nothing.
        anthropic.APIError: If the request fails.
        ValueError: If the reply names something outside the list.
    """
    names = Literal[tuple([s.name for s in subtopics] + [OTHER])]
    reply_type = create_model("Reply", subtopics=(list[names], ...))
    instructions = (
        f"{INSTRUCTIONS}\n\nTopic: {topic}\n\nSubtopics:\n{format_subtopics(subtopics)}"
    )
    reply, model = ask(client, instructions, paper_text(paper), reply_type)
    if not reply.subtopics:
        raise RuntimeError("Claude chose no subtopic.")
    return Tag(list(dict.fromkeys(reply.subtopics)), model, PROMPT_VERSION)


def classify(topic, subtopics, papers):
    """Tag several papers at once, handing each back as it finishes.

    Args:
        topic (str): The research topic.
        subtopics (list[subtopics.Subtopic]): The frozen list.
        papers (list[source.Paper]): Papers to tag.

    Yields:
        tuple[source.Paper, Tag | None, str | None]: The paper with its tag, or
        with `None` and the reason if Claude gave no usable answer for it.

    Raises:
        RuntimeError: If the key is not set.
        anthropic.APIError: If a request fails; the remaining ones are dropped.
    """
    client = make_client()
    pool = ThreadPoolExecutor(config.CLASSIFY_WORKERS)
    try:
        futures = {
            pool.submit(classify_paper, client, topic, subtopics, paper): paper
            for paper in papers
        }
        for future in as_completed(futures):
            try:
                tag = future.result()
            except (RuntimeError, ValueError) as error:
                yield futures[future], None, str(error)
                continue
            yield futures[future], tag, None
    finally:
        pool.shutdown(cancel_futures=True)
