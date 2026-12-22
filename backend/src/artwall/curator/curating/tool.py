"""The tool with which the Curator saves the details of an artwork. It keeps the
rules of curating, so that no answer of the model gets around them."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Annotated, Literal

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from pydantic_ai import RunContext

from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.record import Candidate
from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.curation import (
    CURATOR,
    Curated,
    Curation,
    Value,
    why_it_stays,
)
from artwall.curator.curating.choosing import (
    Name,
    Names,
    SuggestionInput,
    style_origin,
    suggested,
    usable,
)
from artwall.curator.curating.missing import Asked, missing_after
from artwall.curator.curating.staying import (
    refuse_when_it_stays,
    those_that_stay,
    told_more,
)
from artwall.curator.curating.texts import Notes, Reason, plain, whole_notes
from artwall.curator.curating.titles import NOT_ACCEPTED, check_title
from artwall.curator.exceptions import RefusedError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.art import ArtworkId
from artwall.curator.tools.asking_again import AskedAgain, ask_again
from artwall.curator.tools.places import named
from artwall.curator.tools.searching import result_for_model
from artwall.curator.tools.sources import Reference, with_details
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

NOT_IN_TASK = "You can only save the details of the works of art of this task."
NO_RESULT = (
    "Give the reference of the result that is the same work as result. Without one, say"
    " “no clear match”."
)
NOT_FOUND = (
    "There is no result with this reference in this task. A match must be a result"
    " that a source returned in this task."
)
Verdict = Literal["the same work", "no clear match"]
Saved = dict[str, Curation]
MAX_CONSIDERED = 10
MAX_DESCRIPTION = 500
SENTENCES = range(2, 5)
_SENTENCE_END = re.compile(r"[.!?]+[”’\"')]*(?=\s|$)")
SHORT = "Write two to four sentences, at most 500 characters."


class Considered(BaseModel):
    """A result that the Curator considered, and why it is not the same work."""

    result: Reference
    why: Annotated[
        str,
        Field(
            max_length=200,
            description="In a few plain words, such as “Same place, other boats”.",
        ),
    ]


def _found(ctx: RunContext[Workbench], reference: str | None) -> FoundResult:
    """Return a result that this task found, or refuse."""
    found = (
        ctx.deps.library.recent.get(reference)
        if reference in ctx.deps.references
        else None
    )
    if found is None:
        raise RefusedError(NOT_ACCEPTED, NOT_FOUND)
    return found


def _matched(found: FoundResult) -> dict[OriginField, tuple[Value, Origin]]:
    """Return the title, artist, and year of a match, from the source."""
    result = found.result
    values: dict[OriginField, Value | None] = {
        "title": result.title,
        "artist": result.artist,
        "year": result.year,
    }
    return {
        name: (value, found.origin)
        for name, value in values.items()
        if value is not None
    }


def _candidate(found: FoundResult, why: str) -> Candidate:
    result = found.result
    return Candidate(
        source_id=found.source.id,
        source=found.source.name,
        title=result.title,
        artist=result.artist,
        year=result.year,
        style=result.style,
        description=result.description,
        tags=result.tags,
        picture=result.picture,
        link=result.link,
        why=plain(why),
        details_id=result.details_id,
    )


COMPARE_FIRST = (
    "This work of WikiArt can be another one. Look at both pictures first, with"
    " look_at_picture and look_at_found_picture, and use its description only when it is"
    " the same work."
)
NOT_THE_MATCH = "Rewrite a description only from the result that is the same work."


def _described(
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
    found = _found(ctx, rewritten_from)
    if not found.result.description:
        raise RefusedError(
            NOT_ACCEPTED,
            "This result has no description. Write one only from a source's.",
        )
    text = plain(description)
    sentences = len(_SENTENCE_END.findall(text))
    if sentences not in SENTENCES or len(text) > MAX_DESCRIPTION:
        raise RefusedError(NOT_ACCEPTED, SHORT)
    return text, Origin("curator", found.source.name, found.result.link)


def save_details_tool(
    artwork_ids: tuple[str, ...], saved: Saved, choices: Choices = EVERYTHING
) -> Callable[..., Awaitable[Answer]]:
    """Return the tool for the works of a task, which looks at what the user chose.
    It keeps what it accepts in saved, by Artwork ID, until the task is done."""
    asked = Asked()

    async def save_details(
        ctx: RunContext[Workbench],
        id: ArtworkId,
        verdict: Verdict,
        notes: Notes,
        result: Reference | None = None,
        considered: Annotated[list[Considered], Field(max_length=MAX_CONSIDERED)]
        | None = None,
        description: Annotated[str, Field(max_length=2_000)] | None = None,
        description_from: Reference | None = None,
        style: Name | None = None,
        style_from: Reference | None = None,
        why_no_style: Reason | None = None,
        tags: Names | None = None,
        collections: Names | None = None,
        suggestions: Annotated[list[SuggestionInput], Field(max_length=5)]
        | None = None,
    ) -> Answer:
        """Save what you found for a work of art of this task. Say "the same work"
        only with the reference of the result that is the same work, or "no clear
        match"."""
        record = await run_in_threadpool(ctx.deps.library.catalog.curators_art.find, id)
        # What the user has decides what stays, also what the Curator may not know.
        stored = await run_in_threadpool(ctx.deps.library.catalog.find, id)
        if record is None or stored is None or id not in artwork_ids:
            raise RefusedError(NOT_ACCEPTED, NOT_IN_TASK)
        if stored.kind != "art":  # A user changed that since the line above.
            raise RefusedError(NOT_ACCEPTED, NOT_IN_TASK)
        ctx.deps.doing("Saving the details")
        status: Curated = "curated" if verdict == "the same work" else "unable-to-match"
        if description:
            # Before anything else, because looking further would be for nothing.
            refuse_when_it_stays(stored, choices, status)
        if verdict == "the same work" and not result:
            raise RefusedError(NOT_ACCEPTED, NO_RESULT)
        match_reference = result if verdict == "the same work" else None
        # Before the source is asked for its details, which it tells only once.
        lists = await run_in_threadpool(ctx.deps.library.catalog.lists.lists)
        if style:
            [style] = usable(lists, "style", [style])
        chosen_tags = usable(lists, "tag", tags or [])
        chosen_collections = usable(lists, "collection", collections or [])
        new_entries = suggested(lists, suggestions or [])
        if not plain(notes):
            raise RefusedError(NOT_ACCEPTED, "Write notes for the user.")
        fields: dict[OriginField, tuple[Value, Origin]] = {}
        found = None
        other_title = ""
        late: dict[str, object] = {}
        if match_reference in ctx.deps.articles:
            # What it read is about the match, whose source has the facts.
            match_reference = ctx.deps.articles[match_reference]
        if match_reference is not None:
            before = _found(ctx, match_reference)
            other_title = check_title(
                ctx.deps,
                record,
                before,
                replaces=why_it_stays(stored, "title", choices, status) is None,
            )
            found = await with_details(ctx, before)
            if found.result != before.result:
                # The model chose it without having seen these.
                late = {
                    "result": result_for_model(match_reference, found.result),
                    "more": told_more(stored, choices, status),
                }
            fields = _matched(found)
        if description:
            fields["description"] = _described(
                ctx, record.id, description, description_from, match_reference
            )
        if style:
            origin = style_origin(style, style_from, match_reference, found)
            fields["style"] = (style, origin)
        curation = Curation(
            status=status,
            notes=plain(notes),
            fields=fields,
            tags=dict.fromkeys(chosen_tags, CURATOR),
            collections=dict.fromkeys(chosen_collections, CURATOR),
            suggestions=new_entries,
            match=_candidate(found, "") if found else None,
            candidates=()
            if verdict == "the same work"
            else tuple(
                _candidate(_found(ctx, one.result), one.why) for one in considered or []
            ),
        )
        switched_off = await run_in_threadpool(
            ctx.deps.library.catalog.lists.switched_off
        )
        missing = missing_after(stored, curation, choices, lists, switched_off)
        why = plain(why_no_style or "") if missing.style else ""
        ask = {} if why else asked.ask_for_style(id, missing, lists)
        if ask:
            # With what the source told only now, which it will not tell again.
            return Answer(
                {**ask, **late}, (NOT_ACCEPTED,), failed=frozenset({NOT_ACCEPTED})
            )
        # Once nothing else is wrong with it, so that what this finds is told once.
        given_up = status == "unable-to-match"
        again = await ask_again(ctx, record.id) if given_up else AskedAgain()
        silent = ctx.deps.unanswered.silent(record.id) if given_up else []
        finished = whole_notes(other_title, curation.notes, why, silent)
        # By the ID of the task, which a scan may have renamed meanwhile.
        saved[id] = replace(curation, notes=finished)
        return Answer(
            {
                "saved": "Kept. The details are saved once you are done.",
                **those_that_stay(stored, fields, choices, status),
                **asked.ask_for_tags(id, missing),
                **late,
                **again.told,
            },
            (*again.steps, f"Saved the details of {named(record)}"),
            failed=frozenset(again.failed),
        )

    return save_details
