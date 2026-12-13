"""The one place that calls Claude."""

import os

import anthropic

from openreview_scout import config


def make_client():
    """Create the API client from the key in the environment.

    Returns:
        anthropic.Anthropic: A client that retries rate limits.

    Raises:
        RuntimeError: If `ANTHROPIC_API_KEY` is not set.
    """
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("Set ANTHROPIC_API_KEY (see README.md).")
    return anthropic.Anthropic(max_retries=config.API_MAX_RETRIES)


def ask(client, instructions, prompt, reply_type):
    """Send one request and read the reply in a fixed shape.

    Args:
        client (anthropic.Anthropic): From `make_client`.
        instructions (str): System prompt.
        prompt (str): User message.
        reply_type (type[pydantic.BaseModel]): Shape of the reply.

    Returns:
        tuple[pydantic.BaseModel, str]: The reply and the model that wrote it.

    Raises:
        RuntimeError: If Claude stops before finishing its reply.
        anthropic.APIError: If the request fails.
        ValueError: If the reply does not fit `reply_type`.
    """
    response = client.messages.parse(
        model=config.MODEL,
        max_tokens=16000,
        system=instructions,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": config.EFFORT},
        output_format=reply_type,
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Claude did not finish ({response.stop_reason}).")
    return response.parsed_output, response.model
