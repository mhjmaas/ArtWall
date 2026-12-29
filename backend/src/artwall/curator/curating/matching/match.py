"""The result that the Curator says is the same work, once it passed Artwall's check."""

from __future__ import annotations

from dataclasses import dataclass, field

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.new_values import Value
from artwall.catalog.saving.what_stays import why_it_stays
from artwall.core.codes import ToldCode
from artwall.curator.curating.matching.confirmed import (
    check_artist,
    was_not_recognized,
    why_not_confirmed,
)
from artwall.curator.curating.matching.results import facts_of, found_in_task
from artwall.curator.curating.matching.titles import check_title
from artwall.curator.curating.matching.web_titles import why_title_not_proven
from artwall.curator.curating.matching.years import YEAR_FROM, year_from_another
from artwall.curator.curating.staying import told_more
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED
from artwall.curator.tools.details import with_details, with_details_if_quick
from artwall.curator.tools.references import reference_in
from artwall.curator.tools.searching import result_for_model
from artwall.curator.workbench import Workbench
from artwall.lookup.results.in_languages import artist_told, titles_to_keep
from artwall.lookup.results.recent import FoundResult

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
    titles: dict[str, str] = field(default_factory=dict)
    """The titles that the work keeps, by language."""
    artist: ToldArtist | None = None
    """What the source tells about the artist."""
    not_confirmed: tuple[ToldCode, ...] = ()
    """What Artwall has to tell when Artwall did not recognize the work in it."""
    was_not_recognized: bool = False
    """Whether Artwall compared its picture with the work, and did not recognize it."""
    about_title: tuple[ToldCode, ...] = ()
    """What Artwall has to tell when the title is another one than the file's."""
    year_from: str = ""
    """Where a year came from that this result does not name."""
    late: dict[str, object] = field(default_factory=dict)
    """What a source told only now, which the model did not see before it chose."""


async def match_of(
    workbench: Workbench,
    record: ArtworkRecord,
    stored: ArtworkRecord,
    reference: str,
    choices: Choices,
) -> Match:
    """Return the match with this reference, or refuse it. The work is given as the
    Curator may know it, and as it is stored."""
    reference = reference_in(workbench, reference)
    # What it read is about the match, whose source has the facts.
    reference = workbench.articles.get(reference, reference)
    if reference in workbench.web.leads:
        raise RefusedError(NOT_ACCEPTED, ONLY_A_LEAD)
    before = found_in_task(workbench, reference)
    about_title = check_title(
        workbench,
        record,
        before,
        replaces=why_it_stays(stored, "title", choices, "curated") is None,
    )
    check_artist(workbench, record, before)
    found = await with_details(workbench, before)
    late: dict[str, object] = {}
    if found.result != before.result:
        late = {
            "result": result_for_model(reference, found.result),
            "more": told_more(stored, choices),
        }
    not_confirmed = why_not_confirmed(
        workbench, record.id, (before, found)
    ) or why_title_not_proven(workbench, record, reference)
    fields = facts_of(found)
    year_from = ""
    lacks_year = "year" not in fields and not stored.year
    if lacks_year and why_it_stays(stored, "year", choices, "curated") is None:
        year_from = await _add_year(workbench, record.id, found, fields, late)
    return Match(
        found,
        fields,
        titles=titles_to_keep(found),
        artist=artist_told(found, is_certain=not not_confirmed),
        not_confirmed=not_confirmed,
        was_not_recognized=was_not_recognized(workbench, record.id, (before, found)),
        about_title=about_title,
        year_from=year_from,
        late=late,
    )


async def _add_year(
    workbench: Workbench,
    artwork_id: str,
    match: FoundResult,
    fields: dict[OriginField, tuple[Value, Origin]],
    late: dict[str, object],
) -> str:
    """Add the year of another result that is surely the same work, if there is one,
    and what its source told only now. Return what the model has to hear about it."""
    before = year_from_another(workbench, artwork_id, match)
    if before is None or before.result.year is None:
        return ""
    # Only for the link, so the match and the year do not wait for it.
    other = await with_details_if_quick(workbench, before)
    fields["year"] = (before.result.year, other.origin)
    if other.result != before.result:
        # The model can still choose that one.
        late["year_result"] = result_for_model(other.reference, other.result)
    return YEAR_FROM.format(year=before.result.year, source=other.source.name)
