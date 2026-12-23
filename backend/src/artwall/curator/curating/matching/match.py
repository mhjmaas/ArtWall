"""The result that the Curator says is the same work, once it passed Artwall's check."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic_ai import RunContext

from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.choices import Choices
from artwall.catalog.curation import Value, why_it_stays
from artwall.curator.curating.matching.confirmed import (
    check_artist,
    why_not_confirmed,
)
from artwall.curator.curating.matching.results import facts_of, found_in_task
from artwall.curator.curating.matching.titles import check_title
from artwall.curator.curating.matching.web_titles import why_title_not_proven
from artwall.curator.curating.matching.years import YEAR_FROM, year_from_another
from artwall.curator.curating.staying import told_more
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.curator.tools.searching import result_for_model
from artwall.curator.tools.sources import with_details, with_more_details
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

ONLY_A_LEAD = (
    "This is a lead from the web, whose title is that of a page and not of the work."
    " Read its page, and say what the work is with name_web_work. That gives you the"
    " reference to save with."
)


@dataclass(frozen=True)
class Match:
    """A result that is the same work, with all its details."""

    found: FoundResult
    fields: dict[OriginField, tuple[Value, Origin]]
    """The title, artist, and year that it gives the work."""
    not_confirmed: str = ""
    """What the notes have to tell when Artwall did not recognize the work in it."""
    other_title: str = ""
    """What the notes have to tell about another title than the file's."""
    late: dict[str, object] = field(default_factory=dict)
    """What the model has to hear: what a source told only now, and where a year came
    from that this result does not name."""


async def match_of(
    ctx: RunContext[Workbench],
    record: ArtworkRecord,
    stored: ArtworkRecord,
    reference: str,
    choices: Choices,
) -> Match:
    """Return the match with this reference, or refuse it. The work is given as the
    Curator may know it, and as it is stored."""
    if reference in ctx.deps.web.leads:
        raise RefusedError(NOT_ACCEPTED, ONLY_A_LEAD)
    before = found_in_task(ctx, reference)
    other_title = check_title(
        ctx.deps,
        record,
        before,
        replaces=why_it_stays(stored, "title", choices, "curated") is None,
    )
    check_artist(ctx.deps, record, before)
    found = await with_details(ctx, before)
    late: dict[str, object] = {}
    if found.result != before.result:
        # The model chose it without having seen these.
        late = {
            "result": result_for_model(reference, found.result),
            "more": told_more(stored, choices, "curated"),
        }
    not_confirmed = why_not_confirmed(
        ctx.deps, record.id, (before, found)
    ) or why_title_not_proven(ctx.deps, record, reference)
    fields = facts_of(found)
    if (
        "year" in fields
        or stored.year
        or why_it_stays(stored, "year", choices, "curated") is not None
    ):
        return Match(found, fields, not_confirmed, other_title, late)
    late |= await _add_year(ctx, record.id, found, fields)
    return Match(found, fields, not_confirmed, other_title, late)


async def _add_year(
    ctx: RunContext[Workbench],
    artwork_id: str,
    match: FoundResult,
    fields: dict[OriginField, tuple[Value, Origin]],
) -> dict[str, object]:
    """Add the year of another result that is surely the same work, if there is one.
    Return what the model has to hear about it."""
    before = year_from_another(ctx.deps, artwork_id, match)
    if before is None or before.result.year is None:
        return {}
    # Only for the link, so the match and the year do not wait for it.
    other = await with_more_details(ctx, before)
    fields["year"] = (before.result.year, other.origin)
    told: dict[str, object] = {
        "year": YEAR_FROM.format(year=before.result.year, source=other.source.name)
    }
    if other.result != before.result:
        # The source will not tell this again, when the model still chooses that one.
        told["year_result"] = result_for_model(other.reference, other.result)
    return told
