"""Propose and refine the subtopic list of a topic with Claude."""

from dataclasses import dataclass

from pydantic import BaseModel

from openreview_scout.claude.llm import ask, make_client

# Always offered when classifying, so a paper that fits nowhere is not forced.
OTHER = "Other"

INSTRUCTIONS = (
    "You organise accepted machine learning papers on one research topic into "
    "subtopics. Propose 5 to 10 subtopics, defined relative to the topic, that "
    "between them cover the papers and overlap as little as possible. Give each a "
    "short name without colons and a one-sentence description that says what kind "
    "of paper belongs in it. Describe in general terms, without naming particular "
    "papers, models or methods, so the list also fits papers you have not seen. "
    f"Do not add a catch-all: '{OTHER}' already exists."
)


@dataclass(frozen=True)
class Subtopic:
    """One subtopic.

    Attributes:
        name (str): Short label, without colons.
        description (str): Which papers belong in it. May be empty.
    """

    name: str
    description: str


class Proposal(BaseModel):
    """Shape of Claude's reply.

    Attributes:
        subtopics (list[Entry]): The proposed list.
    """

    class Entry(BaseModel):
        """One proposed subtopic, with the fields of `Subtopic`."""

        name: str
        description: str

    subtopics: list[Entry]


def format_subtopics(subtopics):
    """Write a list as editable text.

    Args:
        subtopics (list[Subtopic]): The list.

    Returns:
        str: One `name: description` line per subtopic.
    """
    return "\n".join(f"{s.name}: {s.description}" for s in subtopics)


def parse_subtopics(text):
    """Read the edited text back into a list.

    Args:
        text (str): One `name: description` per line. The description is
            optional and blank lines are skipped.

    Returns:
        list[Subtopic]: The list, in order.

    Raises:
        ValueError: If the list is empty, a line has no name, a name repeats,
            or a line uses a reserved name (`Other`, `venue`, `year`,
            `not classified`).
    """
    subtopics = []
    # The other three are column names of the subtopic counts.
    seen = {OTHER.lower(), "venue", "year", "not classified"}
    for line in text.splitlines():
        if not line.strip():
            continue
        name, _, description = (part.strip() for part in line.partition(":"))
        if not name:
            raise ValueError(f"No name in the line: {line.strip()}")
        if name.lower() in seen:
            raise ValueError(f"Remove the repeated or reserved name: {name}")
        seen.add(name.lower())
        subtopics.append(Subtopic(name, description))
    if not subtopics:
        raise ValueError("The subtopic list is empty.")
    return subtopics


def paper_text(paper):
    """Write a paper as Claude reads it.

    Args:
        paper (source.Paper): The paper.

    Returns:
        str: Title and abstract.
    """
    return f"Title: {paper.title}\nAbstract: {paper.abstract or '(none)'}"


def propose(topic, papers):
    """Ask Claude for a subtopic list from the matched papers.

    Args:
        topic (str): The research topic.
        papers (list[source.Paper]): At least one paper.

    Returns:
        list[Subtopic]: The proposed list.

    Raises:
        RuntimeError: If the key is not set or Claude does not finish.
        anthropic.APIError: If the request fails.
        ValueError: If the reply cannot be read.
    """
    return _request(f"Topic: {topic}\n\n" + _all_papers(papers))


def refine(topic, papers, subtopics, request):
    """Ask Claude to change a subtopic list.

    Args:
        topic (str): The research topic.
        papers (list[source.Paper]): The papers the list must cover.
        subtopics (list[Subtopic]): The current list.
        request (str): What the user wants changed.

    Returns:
        list[Subtopic]: The whole list after the change.

    Raises:
        RuntimeError: If the key is not set or Claude does not finish.
        anthropic.APIError: If the request fails.
        ValueError: If the reply cannot be read.
    """
    return _request(
        f"Topic: {topic}\n\n{_all_papers(papers)}\n\n"
        f"Current subtopics:\n{format_subtopics(subtopics)}\n\n"
        f"Change the list as follows and return the whole list: {request}"
    )


def _all_papers(papers):
    """Join the papers into one block of text.

    Args:
        papers (list[source.Paper]): Papers.

    Returns:
        str: Each paper's title and abstract, separated by blank lines.
    """
    return "Papers:\n\n" + "\n\n".join(paper_text(paper) for paper in papers)


def _request(prompt):
    """Send a prompt that asks for a list, and clean the names.

    Args:
        prompt (str): User message.

    Returns:
        list[Subtopic]: Claude's list, without `Other` or repeated names, and
        with colons and line breaks removed.

    Raises:
        RuntimeError: If the key is not set or Claude does not finish.
        anthropic.APIError: If the request fails.
        ValueError: If the reply cannot be read.
    """
    reply, _ = ask(make_client(), INSTRUCTIONS, prompt, Proposal)
    subtopics = {}
    for entry in reply.subtopics:
        name = " ".join(entry.name.replace(":", " -").split())
        if name and name.lower() != OTHER.lower():
            description = " ".join(entry.description.split())
            subtopics.setdefault(name.lower(), Subtopic(name, description))
    return list(subtopics.values())
