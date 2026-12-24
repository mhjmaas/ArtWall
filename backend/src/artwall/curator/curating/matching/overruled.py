"""A picture that Artwall recognized while the Curator says "no clear match", or saves
another result that no picture confirmed.

The files of users are often crops for a wide screen, and a model takes another format
or a missing edge for another work. Only a result by the artist of the user's work
overrules the Curator, because one by another artist can be a copy. Any other picture in
which Artwall recognized the work is a reason to ask whether the Curator is sure.
"""

from __future__ import annotations

from collections.abc import Sequence

from artwall.artworks.record import ArtworkRecord
from artwall.curator.curating.matching.artists import is_by
from artwall.curator.curating.matching.confirmed import (
    recognized_in,
    recognized_results,
)
from artwall.curator.curating.matching.match import Match
from artwall.curator.curating.matching.titles import has_same_title
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

MOST_TOLD = 3
RECOGNIZED = (
    "Artwall recognized the user's work in the picture of result {reference} from"
    " {source}, by the same artist, so there is a match. The user's file is often a crop"
    " of the whole work, so another format or missing edges do not make it another work."
)
COMPARE_AGAIN = (
    " Compare the pictures once more with that in mind, and look only at those that you"
    " did not see yet."
)
THEN_SAVE_IT = " Then save the details with that result as result."
SAVE_IT = " Save the details with that result as result."
ONLY_WHEN = (
    " Only when you are sure that it is another work, say “no clear match” again, and"
    " say why in why_not_the_same."
)
BETTER_MATCH = (
    "Artwall recognized the user's work in the picture of result {reference} from"
    " {source}, by the same artist, while no picture confirms the result that you gave."
    " Save the details with {reference} as result. Only when you are sure that it is"
    " another work, save the same details again."
)
IN_ANOTHER_PICTURE = (
    "Artwall recognized the user's work in the picture of {other} from {source}, but"
    " not in that of {reference}, which you gave as result."
)
# When the other one is a result that can be saved.
MAY_BE_THE_MATCH = " So {other} may be the match."
SAVE_THE_OTHER = (
    " Save the details with {other} as result if that is the same work. Save the same"
    " details again only when you are sure that {reference} is the same work instead."
    " When neither is, say “no clear match”, with both among those you considered."
)
# When it is only a lead, or its title is not proven.
TITLE_CAN_BE_WRONG = (
    " So the title that {source} gives can be wrong, and a result with another"
    " composition is another work, also when its title fits."
)
ONLY_WHEN_SURE = (
    " Only when you are sure that it is the same work, save the same details again."
    " Otherwise say “no clear match”, with this result among those you considered."
)


def overruled(workbench: Workbench, record: ArtworkRecord) -> list[FoundResult]:
    """Return the results by the artist of the user's work in whose pictures Artwall
    recognized it, the likeliest first: those with the title of the user's work, and of
    those the closest. A version or a copy can be recognized too."""

    by_artist = [
        one
        for one in recognized_results(workbench, record.id)
        if is_by(record, one.result.artist)
    ]
    return sorted(by_artist, key=lambda one: not _has_same_title(record, one))


def _has_same_title(record: ArtworkRecord, found: FoundResult) -> bool:
    result = found.result
    titles = [title for title in (result.title, *result.names) if title]
    return has_same_title(record, titles, result.artist)


def about_overruled(
    found: Sequence[FoundResult], *, gives_up: bool, sees_pictures: bool
) -> dict[str, object]:
    """Return what to tell the model about these results before it gives the work up, or
    saves a match that is not confirmed."""
    first = found[0]
    problem = BETTER_MATCH
    if gives_up:
        save_it = COMPARE_AGAIN + THEN_SAVE_IT if sees_pictures else SAVE_IT
        problem = RECOGNIZED + save_it + ONLY_WHEN
    return {
        "problem": problem.format(reference=first.reference, source=first.source.name),
        "recognized": [
            {
                "reference": one.reference,
                "source": one.source.name,
                "title": one.result.title,
                "artist": one.result.artist,
                "year": one.result.year,
            }
            for one in found[:MOST_TOLD]
        ],
    }


def about_another_picture(
    workbench: Workbench, record: ArtworkRecord, match: Match | None
) -> str:
    """Return what to ask the model before it saves a match in whose picture Artwall did
    not recognize the work, although it recognized it in another: in a result, whoever
    that is by, or else in a lead from the web. Nothing for any other match."""
    if match is None or not match.was_not_recognized:
        return ""
    results = recognized_results(workbench, record.id)
    others = results or recognized_in(workbench, record.id)
    if not others:
        return ""
    # A model without pictures cannot save one with another title.
    can_be_saved = [
        one
        for one in results
        if workbench.sees_pictures or _has_same_title(record, one)
    ]
    other = (can_be_saved or others)[0]
    why, what_to_do = "", ONLY_WHEN_SURE
    if can_be_saved:
        why, what_to_do = MAY_BE_THE_MATCH, SAVE_THE_OTHER
    elif not results:
        why = TITLE_CAN_BE_WRONG
    compare = COMPARE_AGAIN if workbench.sees_pictures else ""
    return (IN_ANOTHER_PICTURE + why + compare + what_to_do).format(
        other=other.reference,
        source=other.source.name,
        reference=match.found.reference,
    )
