"""Telling whether the pictures confirm that a result is the user's work.

Only Artwall's own recognition confirms it. That the Curator looked at both pictures is
enough to save a match, but not to confirm it, because it can be sure and wrong.
"""

from __future__ import annotations

from collections.abc import Sequence

from artwall.artworks.record import ArtworkRecord
from artwall.curator.curating.advice import GIVE_UP, LOOK_AT_BOTH, NOT_RECOGNIZED
from artwall.curator.curating.matching.artists import names_another_artist
from artwall.curator.curating.texts import MAX_SOURCE_NAME
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED
from artwall.curator.workbench import Workbench
from artwall.lookup.found_text import shortened
from artwall.lookup.recent_results import FoundResult

LOOK_FIRST = f" {LOOK_AT_BOTH} Save only then."
OTHER_ARTIST = (
    "This result is by another artist than the file's. That can be the engraver or"
    " another name of the artist, but also somebody who made a copy or a work with the"
    " same title, and only the pictures tell."
)
CANNOT_LOOK = (
    f" {NOT_RECOGNIZED} If it was not compared yet, search for it again. With"
    f" same_picture it is accepted. {GIVE_UP}"
)
NO_PICTURE = (
    " It has no picture to compare. Unless another result is the same work, say “no"
    " clear match”, with this one among those you considered."
)
# What the notes tell the user about a match that is not confirmed.
GAVE_NO_PICTURE = "Match not confirmed: {source} gave no picture to compare."
NOTES_NOT_RECOGNIZED = (
    "Match not confirmed: Artwall did not recognize your work in the picture from"
    " {source}"
)
NOTES_NOT_COMPARED = (
    "Match not confirmed: Artwall did not compare your work with the picture from"
    " {source}"
)
# How either of these two goes on.
CURATOR_LOOKED = ". The Curator looked at both pictures and found it the same."
CURATOR_DID_NOT_LOOK = ", and the Curator did not look at both pictures."


def is_recognized(workbench: Workbench, artwork_id: str, found: FoundResult) -> bool:
    """Tell whether Artwall recognized the work in the picture of a result, whoever that
    is by: a copy can be so close that it is recognized too."""
    return (artwork_id, found.result.picture) in workbench.recognized


def recognized_in(workbench: Workbench, artwork_id: str) -> list[FoundResult]:
    """Return the results, and the leads from the web, in whose pictures Artwall
    recognized a work, the closest first."""
    how_close = workbench.recognized
    found = [
        one
        for one in map(workbench.library.recent.get, workbench.references)
        if one is not None
        # An article about a result has the picture of that result.
        and one.reference not in workbench.articles
        and is_recognized(workbench, artwork_id, one)
    ]
    found.sort(
        key=lambda one: (
            -how_close[artwork_id, one.result.picture or ""],
            one.found_at,
            one.result.title or "",
            one.reference,
        )
    )
    return found


def recognized_results(workbench: Workbench, artwork_id: str) -> list[FoundResult]:
    """Return those of them that can be a match, each once although a task can find it
    more often. A picture on the web tells that the work is there, but not what it is
    called."""
    once: dict[tuple[str, str | None, str | None], FoundResult] = {}
    for one in recognized_in(workbench, artwork_id):
        if not workbench.web.is_no_match(one.reference):
            once.setdefault((one.source.id, one.result.link, one.result.picture), one)
    return list(once.values())


def has_seen_both(workbench: Workbench, artwork_id: str, found: FoundResult) -> bool:
    """Tell whether the model has seen the user's picture and that of a result, also
    when it looked at that by another reference: every search that finds a result, and
    every article about it, gives it a new one."""
    looked_at = workbench.looked_at
    if artwork_id not in looked_at:
        return False
    if found.reference in looked_at:
        return True
    seen = map(workbench.library.recent.get, looked_at & workbench.references)
    return found.result.picture is not None and any(
        one is not None and one.result.picture == found.result.picture for one in seen
    )


def was_not_recognized(
    workbench: Workbench, artwork_id: str, match: Sequence[FoundResult]
) -> bool:
    """Tell whether Artwall compared the work with the picture of a match, given as for
    why_not_confirmed, and did not recognize it."""
    pictures = {(artwork_id, one.result.picture) for one in match if one.result.picture}
    return pictures.isdisjoint(workbench.recognized) and not pictures.isdisjoint(
        workbench.compared
    )


def why_not_confirmed(
    workbench: Workbench, artwork_id: str, match: Sequence[FoundResult]
) -> str:
    """Return what the notes tell about a match, or nothing when Artwall recognized the
    work in its picture. The match is given as it was found and with its details, which
    can come with another address of the picture that was compared."""
    if any(is_recognized(workbench, artwork_id, one) for one in match):
        return ""
    if not any(one.result.picture for one in match):
        why = GAVE_NO_PICTURE
    else:
        why = (
            NOTES_NOT_RECOGNIZED
            if was_not_recognized(workbench, artwork_id, match)
            else NOTES_NOT_COMPARED
        )
        looked = any(has_seen_both(workbench, artwork_id, one) for one in match)
        why += CURATOR_LOOKED if looked else CURATOR_DID_NOT_LOOK
    return why.format(source=shortened(match[-1].picture_source, MAX_SOURCE_NAME))


def check_artist(
    workbench: Workbench, record: ArtworkRecord, found: FoundResult
) -> None:
    """Refuse a match by another artist than the user's work, unless Artwall recognized
    the work or the Curator looked at both pictures."""
    if not names_another_artist(record, found.result):
        return
    if is_recognized(workbench, record.id, found):
        return
    if has_seen_both(workbench, record.id, found):
        return
    if found.result.picture is None:
        what_to_do = NO_PICTURE
    elif workbench.sees_pictures:
        what_to_do = LOOK_FIRST
    else:
        what_to_do = CANNOT_LOOK
    raise RefusedError(NOT_ACCEPTED, OTHER_ARTIST + what_to_do)
