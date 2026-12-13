"""Propose light variants of the seed keywords with Claude."""

from pydantic import BaseModel

from openreview_scout.claude.llm import ask, make_client
from openreview_scout.papers.match import compile_phrase

INSTRUCTIONS = (
    "The user searches titles and abstracts of machine learning conference papers "
    "by exact phrase. Given seed phrases for one research topic, propose light "
    "variants that authors write for the same concept: spelled-out or abbreviated "
    "forms, other spellings, and rewordings such as a changed word order. The search "
    "ignores case, treats hyphens as spaces and also matches a plural 's', so leave "
    "out variants that differ only in those, and write the singular. Keep each "
    "variant as specific as its seed, because a broader phrase matches unrelated "
    "papers. Propose only phrases likely to appear in a paper; the list may be empty."
)


class Variants(BaseModel):
    """Shape of Claude's reply.

    Attributes:
        variants (list[str]): Proposed phrases.
    """

    variants: list[str]


def add_variants(seeds, variants):
    """Append the variants that would match something new.

    Args:
        seeds (list[str]): The user's phrases, kept as they are.
        variants (list[str]): Proposed phrases.

    Returns:
        list[str]: The seeds, then each variant that no earlier phrase already
        matches.

    Raises:
        ValueError: If a phrase contains no words.
    """
    phrases = list(seeds)
    for variant in variants:
        phrase = " ".join(variant.split())
        if not any(compile_phrase(kept).fullmatch(phrase) for kept in phrases):
            phrases.append(phrase)
    return phrases


def expand_keywords(seeds):
    """Ask Claude for variants of the seed phrases.

    Args:
        seeds (list[str]): At least one phrase.

    Returns:
        list[str]: The seeds followed by the new variants, for the user to
        approve.

    Raises:
        RuntimeError: If `ANTHROPIC_API_KEY` is not set, or Claude stops before
            finishing its reply.
        anthropic.APIError: If the request fails.
        ValueError: If a phrase contains no words, or the reply cannot be parsed.
    """
    prompt = "Seed phrases:\n" + "\n".join(seeds)
    reply, _ = ask(make_client(), INSTRUCTIONS, prompt, Variants)
    return add_variants(seeds, reply.variants)
