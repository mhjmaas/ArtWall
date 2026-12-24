"""The tool with which the Curator saves the details of an artwork. It keeps the
rules of curating, so that no answer of the model gets around them."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Annotated, Literal

from fastapi.concurrency import run_in_threadpool
from pydantic import Field
from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.curation import (
    CURATOR,
    Curated,
    Curation,
    apply_curation,
)
from artwall.curator.curating.artist_names import ArtistAs, which_artist
from artwall.curator.curating.choosing import (
    Name,
    Names,
    SuggestionInput,
    style_origin,
    suggested,
    usable,
)
from artwall.curator.curating.description import Description, described
from artwall.curator.curating.matching.confirmed import (
    OTHERS_NOT_CONFIRMED,
    STILL_NOT_CONFIRMED,
)
from artwall.curator.curating.matching.match import Match, match_of
from artwall.curator.curating.matching.overruled import overruled
from artwall.curator.curating.matching.results import (
    Considered,
    candidate,
    found_in_task,
)
from artwall.curator.curating.questions import Questions, missing_after
from artwall.curator.curating.staying import (
    refuse_when_it_stays,
    those_that_stay,
)
from artwall.curator.curating.texts import (
    Added,
    Notes,
    WhyNoStyle,
    WhyNotTheSame,
    plain,
    refuse_when_endless,
    whole_notes,
)
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.curator.tools.answers import Answer, problem
from artwall.curator.tools.art import ArtworkId
from artwall.curator.tools.asking_again import can_decide
from artwall.curator.tools.last_look import LastLook, look_once_more
from artwall.curator.tools.places import named
from artwall.curator.tools.references import Reference, reference_in
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

NOT_IN_TASK = "You can only save the details of the works of art of this task."
NO_RESULT = (
    "Give the reference of the result that is the same work as result. Without one, say"
    " “no clear match”."
)
Verdict = Literal["the same work", "no clear match"]
Saved = dict[str, Curation]
MAX_CONSIDERED = 10


async def _work_to_save(
    ctx: RunContext[Workbench], artwork_id: str, artwork_ids: tuple[str, ...]
) -> tuple[ArtworkRecord, ArtworkRecord]:
    """Return a work of the task as the Curator may know it, and as it is stored, or
    refuse it."""
    catalog = ctx.deps.library.catalog
    record = await run_in_threadpool(catalog.curators_art.find, artwork_id)
    # What the user has decides what stays, also what the Curator may not know.
    stored = await run_in_threadpool(catalog.find, artwork_id)
    if record is None or stored is None or artwork_id not in artwork_ids:
        raise RefusedError(NOT_ACCEPTED, NOT_IN_TASK)
    if stored.kind != "art":  # A user changed that since the lines above.
        raise RefusedError(NOT_ACCEPTED, NOT_IN_TASK)
    return record, stored


async def _last_look(
    ctx: RunContext[Workbench], record: ArtworkRecord, *, gives_up: bool
) -> tuple[LastLook, list[FoundResult]]:
    """Look once more before a work is given up, in one round, so that all that there is
    to ask takes few requests. Return what came of it, and the results that Artwall
    recognized although the Curator found no match."""
    if not gives_up:
        return LastLook(), []
    look = await look_once_more(ctx, record)
    return look, overruled(ctx.deps, record)


async def _web_state(
    ctx: RunContext[Workbench], *, gives_up: bool
) -> tuple[bool, bool]:
    """Tell for a work that is given up whether the web is still to be searched, and
    whether it was not because the searches of the month are used up."""
    web = ctx.deps.web
    if not gives_up:
        return False, False
    state = await run_in_threadpool(ctx.deps.library.web.state)
    is_left = web.offered and not web.tried and state == "ready"
    return is_left, state == "spent" and not web.searched


def _not_confirmed(
    stored: ArtworkRecord, curation: Curation, choices: Choices, match: Match | None
) -> str:
    """Return what the notes tell when the match that the work ends up with is not
    confirmed: this one, or one from before of which it keeps details."""
    if not apply_curation(stored, curation, choices).match_not_confirmed:
        return ""
    if match and "details" in choices.parts:
        return match.not_confirmed or OTHERS_NOT_CONFIRMED
    return STILL_NOT_CONFIRMED


def _silent(workbench: Workbench, artwork_id: str) -> list[str]:
    """Return the names of the sources, and of the service that searches the web, that
    did not answer for a work."""
    names = workbench.unanswered.silent(artwork_id)
    return [*names, workbench.web.silent] if workbench.web.silent else names


def save_details_tool(
    artwork_ids: tuple[str, ...], saved: Saved, choices: Choices = EVERYTHING
) -> Callable[..., Awaitable[Answer]]:
    """Return the tool for the works of a task, which looks at what the user chose.
    It keeps what it accepts in saved, by Artwork ID, until the task is done."""
    questions = Questions()

    async def save_details(
        ctx: RunContext[Workbench],
        id: ArtworkId,
        verdict: Verdict,
        notes: Notes,
        result: Reference | None = None,
        artist_as: ArtistAs | None = None,
        considered: Annotated[list[Considered], Field(max_length=MAX_CONSIDERED)]
        | None = None,
        description: Description | None = None,
        description_from: Reference | None = None,
        style: Name | None = None,
        style_from: Reference | None = None,
        why_no_style: WhyNoStyle | None = None,
        tags: Names | None = None,
        collections: Names | None = None,
        suggestions: Annotated[list[SuggestionInput], Field(max_length=5)]
        | None = None,
        why_not_the_same: WhyNotTheSame | None = None,
    ) -> Answer:
        """Save what you found for a work of art of this task. Say "the same work"
        only with the reference of the result that is the same work, or "no clear
        match"."""
        record, stored = await _work_to_save(ctx, id, artwork_ids)
        ctx.deps.doing("Saving the details")
        whys = [one.why for one in considered or []]
        belongs = [one.what_belongs_here for one in suggestions or []]
        refuse_when_endless([notes, why_no_style, why_not_the_same, *whys, *belongs])
        status: Curated = "curated" if verdict == "the same work" else "unable-to-match"
        if description:
            # Before anything else, because looking further would be for nothing.
            refuse_when_it_stays(stored, choices, status)
        if verdict == "the same work" and not result:
            raise RefusedError(NOT_ACCEPTED, NO_RESULT)
        result, description_from, style_from = (
            one and reference_in(ctx.deps, one)
            for one in (result, description_from, style_from)
        )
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
        if match_reference in ctx.deps.articles:
            # What it read is about the match, whose source has the facts.
            match_reference = ctx.deps.articles[match_reference]
        match = (
            await match_of(ctx, record, stored, match_reference, choices)
            if match_reference is not None
            else None
        )
        found = match.found if match else None
        late = match.late if match else {}
        fields = {**match.fields} if match else {}
        try:
            if description:
                fields["description"] = described(
                    ctx, record.id, description, description_from, match_reference
                )
            if style:
                origin = style_origin(style, style_from, match_reference, found)
                fields["style"] = (style, origin)
        except RefusedError as refused:
            # With what the source told only now, which it will not tell again.
            return Answer(
                {**problem(str(refused)), **late},
                (refused.step,),
                failed=frozenset({refused.step}),
            )
        artist = await which_artist(ctx.deps, stored, match, choices, artist_as)
        if artist.chosen:
            fields["artist"] = (artist.chosen, fields["artist"][1])
        curation = Curation(
            status=status,
            notes=plain(notes),
            fields=fields,
            tags=dict.fromkeys(chosen_tags, CURATOR),
            collections=dict.fromkeys(chosen_collections, CURATOR),
            suggestions=new_entries,
            match=candidate(found, "") if found else None,
            match_not_confirmed=bool(match and match.not_confirmed),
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
        gives_up = status == "unable-to-match" and "details" in choices.parts
        look, recognized = await _last_look(ctx, record, gives_up=gives_up)
        better = (
            overruled(ctx.deps, record)
            if curation.match_not_confirmed and "details" in choices.parts
            else []
        )
        web_is_left, web_is_spent = await _web_state(ctx, gives_up=gives_up)
        # Near its end a task keeps what it gets, because it could end with nothing.
        ask = can_decide(ctx) and questions.ask_before_saving(
            id,
            replace(missing, style=missing.style and not why),
            lists,
            recognized or better,
            gives_up=gives_up,
            sees_pictures=ctx.deps.sees_pictures,
            web_is_left=web_is_left,
            artist=artist,
        )
        if ask:
            # With what the sources told only now, which they will not tell again.
            return Answer(
                {**ask, **late, **look.told(kept=False)},
                (*look.steps, NOT_ACCEPTED),
                failed=frozenset({*look.failed, NOT_ACCEPTED}),
            )
        added = Added(
            not_confirmed=_not_confirmed(stored, curation, choices, match),
            recognized_in=recognized[0].source.name if recognized else "",
            why_not_the_same=plain(why_not_the_same or ""),
            silent=_silent(ctx.deps, record.id) if gives_up else (),
            web_is_spent=web_is_spent,
            why_no_style=why,
        )
        finished = whole_notes(
            match.other_title if match else "", curation.notes, added
        )
        # By the ID of the task, which a scan may have renamed meanwhile.
        saved[id] = replace(curation, notes=finished)
        return Answer(
            {
                "saved": "Kept. The details are saved once you are done.",
                **those_that_stay(stored, fields, choices, status),
                **questions.ask_for_tags(id, missing),
                **late,
                **look.told(kept=True),
            },
            (*look.steps, f"Saved the details of {named(record)}"),
            failed=frozenset(look.failed),
        )

    return save_details
