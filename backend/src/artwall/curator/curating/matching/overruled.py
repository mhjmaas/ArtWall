"""A picture that Artwall recognized while the Curator says "no clear match", or saves
another result that no picture confirmed.

The files of users are often crops for a wide screen, and a model takes another format or
a missing edge for another work. A picture by another artist can be a copy, so only one by
the artist of the user's work counts.
"""

from __future__ import annotations

from collections.abc import Sequence

from artwall.artworks.record import ArtworkRecord
from artwall.curator.curating.matching.artists import is_by
from artwall.curator.curating.matching.confirmed import recognized_results
from artwall.curator.workbench import Workbench
from artwall.lookup.recent_results import FoundResult

MOST_TOLD = 3
RECOGNIZED = (
    "Artwall recognized the user's work in the picture of result {reference} from"
    " {source}, by the same artist, so there is a match. The user's file is often a crop"
    " of the whole work, so another format or missing edges do not make it another work."
)
LOOK_AGAIN = (
    " Look at both pictures with that in mind, and save the details with that result as"
    " result."
)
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


def overruled(workbench: Workbench, record: ArtworkRecord) -> list[FoundResult]:
    """Return the results by the artist of the user's work in whose pictures Artwall
    recognized it, in the order in which they were found."""
    return [
        one
        for one in recognized_results(workbench, record.id)
        if is_by(record, one.result.artist)
    ]


def about_overruled(
    found: Sequence[FoundResult], *, gives_up: bool, sees_pictures: bool
) -> dict[str, object]:
    """Return what to tell the model about these results before it gives the work up, or
    saves a match that is not confirmed."""
    first = found[0]
    problem = BETTER_MATCH
    if gives_up:
        problem = RECOGNIZED + (LOOK_AGAIN if sees_pictures else SAVE_IT) + ONLY_WHEN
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
