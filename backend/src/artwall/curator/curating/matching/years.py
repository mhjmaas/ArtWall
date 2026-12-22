"""The year of a work whose match names none.

A source can have a work without its year while another has it. That other result has to
be the same work as surely as Artwall can tell: a copy by another artist can be
recognized as well, and has a year of its own.
"""

from __future__ import annotations

from artwall.curator.curating.matching.artists import same_artist
from artwall.curator.curating.matching.confirmed import recognized_results
from artwall.curator.curating.matching.titles import same_title
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

YEAR_FROM = (
    "This result names no year. Artwall saves the year {year}, which {source} has for the"
    " same work: it recognized the work there as well, with the same artist and title."
    " Do not write in your notes that the year is not known."
)


def year_from_another(
    workbench: Workbench, artwork_id: str, match: FoundResult
) -> FoundResult | None:
    """Return the result that tells the year of a match without one: Artwall recognized
    the work in it, and it has the artist and the title of the match. That is the first
    with a link, because WikiArt tells its link only with the details. None when there
    is none, or when such results name different years."""
    artist = match.result.artist
    titles = _titles(match)
    if match.result.year is not None or not artist:
        return None
    found = [
        one
        for one in recognized_results(workbench, artwork_id)
        if one.result.year is not None
        and same_artist(artist, one.result.artist)
        and same_title(titles, _titles(one), f"{artist} {one.result.artist}")
    ]
    years = {one.result.year for one in found}
    if len(years) != 1:
        return None
    return next((one for one in found if one.result.link), found[0])


def _titles(found: FoundResult) -> list[str]:
    return [one for one in (found.result.title, *found.result.names) if one]
