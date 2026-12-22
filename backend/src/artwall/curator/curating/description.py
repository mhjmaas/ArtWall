"""The description that the Curator rewrites from a source's, and what it has to keep
to."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.origins import Origin
from artwall.curator.curating.matching.results import found_in_task
from artwall.curator.curating.texts import MAX_ACCEPTED, plain
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.curator.workbench import Workbench

MAX_DESCRIPTION = 500
SENTENCES = range(2, 5)
# Each run of dots is read once, because a model can write thousands.
_SENTENCE_END = re.compile(r"(?<![.!?])[.!?]++[”’\"')]*+(?=\s|$)")
SHORT = "Write two to four sentences, at most 500 characters."
# Without a limit for Pydantic, which would use up the tries of the tool for it.
Description = Annotated[
    str, Field(description="Two to four sentences, at most 500 characters.")
]
COMPARE_FIRST = (
    "This work of WikiArt can be another one. Look at both pictures first, with"
    " look_at_picture and look_at_found_picture, and use its description only when it is"
    " the same work."
)
NOT_THE_MATCH = "Rewrite a description only from the result that is the same work."


def described(
    ctx: RunContext[Workbench],
    artwork_id: str,
    description: str,
    rewritten_from: str | None,
    match: str | None,
) -> tuple[str, Origin]:
    """Return a description that the Curator rewrote from the match's, with an
    origin that names both, or refuse it: another result is another work. An article
    of Wikipedia about the match is as good, and so is what WikiArt tells about it."""
    if not rewritten_from:
        raise RefusedError(
            NOT_ACCEPTED, "Say which result the description is rewritten from."
        )
    if ctx.deps.articles.get(rewritten_from, rewritten_from) != match:
        raise RefusedError(NOT_ACCEPTED, NOT_THE_MATCH)
    compared = {artwork_id, rewritten_from} <= ctx.deps.looked_at
    if rewritten_from in ctx.deps.to_compare and not compared:
        raise RefusedError(NOT_ACCEPTED, COMPARE_FIRST)
    found = found_in_task(ctx, rewritten_from)
    if not found.result.description:
        raise RefusedError(
            NOT_ACCEPTED,
            "This result has no description. Write one only from a source's.",
        )
    if len(description) > MAX_ACCEPTED:
        # Without counting its sentences, which tells nothing about such a text.
        raise RefusedError(NOT_ACCEPTED, f"{_wrong(len(description))} {SHORT}")
    text = plain(description)
    sentences = len(_SENTENCE_END.findall(text))
    if sentences not in SENTENCES or len(text) > MAX_DESCRIPTION:
        raise RefusedError(NOT_ACCEPTED, f"{_wrong(len(text), sentences)} {SHORT}")
    return text, Origin("curator", found.source.name, found.result.link)


def _wrong(characters: int, sentences: int | None = None) -> str:
    """Tell what is wrong with a description: its length, its sentences, or both."""
    wrong = []
    if characters > MAX_DESCRIPTION:
        wrong.append(f"{characters:,} characters")
    if sentences is not None and sentences not in SENTENCES:
        wrong.append(f"{sentences} sentence{'' if sentences == 1 else 's'}")
    return f"It has {' and '.join(wrong)}."
