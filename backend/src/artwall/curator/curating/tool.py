"""The tool with which the Curator saves the details of an artwork. It keeps the
rules of curating, so that no answer of the model gets around them."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Annotated, Literal

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.origins import Origin, OriginField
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
from artwall.curator.curating.description import described
from artwall.curator.curating.missing import Asked, missing_after
from artwall.curator.curating.results import (
    Considered,
    candidate,
    facts_of,
    found_in_task,
)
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

NOT_IN_TASK = "You can only save the details of the works of art of this task."
NO_RESULT = (
    "Give the reference of the result that is the same work as result. Without one, say"
    " “no clear match”."
)
Verdict = Literal["the same work", "no clear match"]
Saved = dict[str, Curation]
MAX_CONSIDERED = 10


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
            before = found_in_task(ctx, match_reference)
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
            fields = facts_of(found)
        if description:
            fields["description"] = described(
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
            match=candidate(found, "") if found else None,
            candidates=()
            if verdict == "the same work"
            else tuple(
                candidate(found_in_task(ctx, one.result), one.why)
                for one in considered or []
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
