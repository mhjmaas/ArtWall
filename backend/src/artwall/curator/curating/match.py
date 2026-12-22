"""The result that the Curator says is the same work, once it passed Artwall's check."""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic_ai import RunContext

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.choices import Choices
from artwall.catalog.curation import why_it_stays
from artwall.curator.curating.results import found_in_task
from artwall.curator.curating.staying import told_more
from artwall.curator.curating.titles import check_title
from artwall.curator.tools.searching import result_for_model
from artwall.curator.tools.sources import with_details
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult


@dataclass(frozen=True)
class Match:
    """A result that is the same work, with all its details."""

    found: FoundResult
    other_title: str = ""
    """What the notes have to tell about another title than the file's."""
    late: dict[str, object] = field(default_factory=dict)
    """What the model has to hear, because the source told it only now."""


async def match_of(
    ctx: RunContext[Workbench],
    record: ArtworkRecord,
    stored: ArtworkRecord,
    reference: str,
    choices: Choices,
) -> Match:
    """Return the match with this reference, or refuse it. The work is given as the
    Curator may know it, and as it is stored."""
    before = found_in_task(ctx, reference)
    other_title = check_title(
        ctx.deps,
        record,
        before,
        replaces=why_it_stays(stored, "title", choices, "curated") is None,
    )
    found = await with_details(ctx, before)
    if found.result == before.result:
        return Match(found, other_title)
    # The model chose it without having seen these.
    late = {
        "result": result_for_model(reference, found.result),
        "more": told_more(stored, choices, "curated"),
    }
    return Match(found, other_title, late)
