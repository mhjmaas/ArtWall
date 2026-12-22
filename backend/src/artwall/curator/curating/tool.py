"""The tool with which the Curator saves the details of an artwork. It keeps the
rules of curating, so that no answer of the model gets around them."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from pydantic_ai import RunContext

from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.record import Candidate
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.curation import (
    CURATOR,
    Curated,
    Curation,
    Suggested,
    Value,
    why_it_stays,
)
from artwall.catalog.lists.entries import ListEntry
from artwall.curator.curating.staying import (
    refuse_when_it_stays,
    those_that_stay,
    told_more,
)
from artwall.curator.curating.titles import NOT_ACCEPTED, check_title
from artwall.curator.exceptions import RefusedError
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.art import ArtworkId
from artwall.curator.tools.places import named
from artwall.curator.tools.sources import (
    Reference,
    result_for_model,
    with_details,
)
from artwall.curator.workbench import Workbench
from artwall.lookup.found_text import shortened
from artwall.lookup.recent_results import FoundResult

MAX_NOTES = 600
NOT_IN_TASK = "You can only save the details of the works of art of this task."
NOT_FOUND = (
    "There is no result with this reference in this task. A match must be a result"
    " that a source returned in this task."
)
Notes = Annotated[
    str,
    Field(
        max_length=MAX_NOTES,
        description="For the user, in plain words: what you found, and why.",
    ),
]
Verdict = Literal["the same work", "no clear match"]
Saved = dict[str, Curation]
MAX_CONSIDERED = 10
MAX_DESCRIPTION = 500
SENTENCES = range(2, 5)
_SENTENCE_END = re.compile(r"[.!?]+[”’\"')]*(?=\s|$)")
SHORT = "Write two to four sentences, at most 500 characters."
Name = Annotated[str, Field(max_length=100)]
Names = Annotated[list[Name], Field(max_length=20)]
_PLURALS: dict[ListName, str] = {
    "style": "styles",
    "tag": "tags",
    "collection": "collections",
}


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


def _plain(text: str) -> str:
    """Return text on one line, without characters that cannot be shown."""
    shown = "".join(
        " " if unicodedata.category(character) in ("Cc", "Cs") else character
        for character in text
    )
    return " ".join(shown.split())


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


class SuggestionInput(BaseModel):
    """A new style, tag, or collection that would suit the work, which the lists
    lack."""

    list: ListName
    name: Name
    what_belongs_here: Annotated[
        str,
        Field(max_length=300, description="One sentence, as you would say it."),
    ]


def _suggested(
    lists: dict[ListName, list[ListEntry]], suggestions: list[SuggestionInput]
) -> tuple[Suggested, ...]:
    """Return new entries for the lists, or refuse one that they have."""
    chosen = []
    for one in suggestions:
        name = _plain(one.name)
        listed = {name_key(entry.name): entry.name for entry in lists[one.list]}
        if name_key(name) in listed:
            raise RefusedError(
                NOT_ACCEPTED,
                f"Your {_PLURALS[one.list]} have “{listed[name_key(name)]}”"
                " already. Choose it instead.",
            )
        if name:
            chosen.append(Suggested(one.list, name, _plain(one.what_belongs_here)))
    return tuple(chosen)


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
        why=_plain(why),
        details_id=result.details_id,
    )


def _usable(
    lists: dict[ListName, list[ListEntry]], list_name: ListName, names: list[str]
) -> tuple[str, ...]:
    """Return names as the user's list spells them, or refuse one that the
    Curator may not use."""
    usable = {
        name_key(entry.name): entry.name
        for entry in lists[list_name]
        if entry.curator_may_use
    }
    spelled = []
    for name in names:
        listed = usable.get(name_key(name))
        if listed is None:
            choose = (
                "Choose another, or none, and suggest a new one."
                if list_name == "style"
                else "Choose others, or suggest a new one."
            )
            raise RefusedError(
                NOT_ACCEPTED,
                f"“{' '.join(name.split())}” is not in your {_PLURALS[list_name]}"
                f" that you may use. {choose}",
            )
        spelled.append(listed)
    return tuple(dict.fromkeys(spelled))


COMPARE_FIRST = (
    "This work of WikiArt can be another one. Look at both pictures first, with"
    " look_at_picture and look_at_found_picture, and use its description only when it is"
    " the same work."
)
NOT_THE_MATCH = "Rewrite a description only from the result that is the same work."
STYLE_NOT_NAMED = (
    "A style comes from a source only when the result that is the same work names"
    " one. Otherwise choose it yourself, without style_from."
)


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
    text = _plain(description)
    sentences = len(_SENTENCE_END.findall(text))
    if sentences not in SENTENCES or len(text) > MAX_DESCRIPTION:
        raise RefusedError(NOT_ACCEPTED, SHORT)
    return text, Origin("curator", found.source.name, found.result.link)


def _style_origin(
    ctx: RunContext[Workbench], style_from: str | None, match: str | None
) -> Origin:
    """Return the origin of a style: the match that names one, or the Curator."""
    if not style_from:
        return CURATOR
    if style_from != match or not _found(ctx, style_from).result.style:
        raise RefusedError(NOT_ACCEPTED, STYLE_NOT_NAMED)
    return _found(ctx, style_from).origin


def save_details_tool(
    artwork_ids: tuple[str, ...], saved: Saved, choices: Choices = EVERYTHING
) -> Callable[..., Awaitable[Answer]]:
    """Return the tool for the works of a task, which looks at what the user chose.
    It keeps what it accepts in saved, by Artwork ID, until the task is done."""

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
        ctx.deps.doing("Saving the details")
        status: Curated = "curated" if verdict == "the same work" else "unable-to-match"
        if description:
            # Before anything else, because looking further would be for nothing.
            refuse_when_it_stays(stored, choices, status)
        fields: dict[OriginField, tuple[Value, Origin]] = {}
        match = None
        other_title = ""
        late: dict[str, object] = {}
        match_reference = result if verdict == "the same work" else None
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
            match = _candidate(found, "")
        if description:
            fields["description"] = _described(
                ctx, record.id, description, description_from, match_reference
            )
        lists = await run_in_threadpool(ctx.deps.library.catalog.lists.lists)
        if style:
            [style] = _usable(lists, "style", [style])
            origin = _style_origin(ctx, style_from, match_reference)
            fields["style"] = (style, origin)
        chosen_tags = _usable(lists, "tag", tags or [])
        chosen_collections = _usable(lists, "collection", collections or [])
        if not _plain(notes):
            raise RefusedError(NOT_ACCEPTED, "Write notes for the user.")
        # By the ID of the task, which a scan may have renamed meanwhile.
        saved[id] = Curation(
            status=status,
            notes=shortened(f"{other_title} {_plain(notes)}".strip(), MAX_NOTES),
            fields=fields,
            tags=dict.fromkeys(chosen_tags, CURATOR),
            collections=dict.fromkeys(chosen_collections, CURATOR),
            suggestions=_suggested(lists, suggestions or []),
            match=match,
            candidates=()
            if verdict == "the same work"
            else tuple(
                _candidate(_found(ctx, one.result), one.why) for one in considered or []
            ),
        )
        return Answer(
            {
                "saved": "Kept. The details are saved once you are done.",
                **those_that_stay(stored, fields, choices, status),
                **late,
            },
            (f"Saved the details of {named(record)}",),
        )

    return save_details
