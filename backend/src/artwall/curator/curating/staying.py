"""Telling the Curator which details stay as they are, while it can still correct its
notes. The rule itself is that of saving, in the catalog."""

from __future__ import annotations

from collections.abc import Collection, Sequence

from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.choices import Choices
from artwall.catalog.curation import Curated, WhyItStays, why_it_stays
from artwall.curator.curating.titles import NOT_ACCEPTED
from artwall.curator.exceptions import RefusedError

WHY_THE_DESCRIPTION_STAYS: dict[WhyItStays, str] = {
    "not-looked-at": "You were not asked to look at the description of this work.",
    "user": "The user wrote or cleared the description of this work, so it stays.",
    "file": (
        "The description of this work is from its file, which is never rewritten."
    ),
    "not-missing": (
        "This work has a description, and you only fill in what is missing."
    ),
    "no-match": "The description of this work stays, because you found no match.",
}
SAVE_WITHOUT = (
    " Save the details again without a description, with notes that do not mention one."
)


def refuse_when_it_stays(
    record: ArtworkRecord, choices: Choices, status: Curated
) -> None:
    """Refuse a description for a work whose description stays."""
    why = why_it_stays(record, "description", choices, status)
    if why is not None:
        raise RefusedError(NOT_ACCEPTED, WHY_THE_DESCRIPTION_STAYS[why] + SAVE_WITHOUT)


def those_that_stay(
    record: ArtworkRecord,
    fields: Collection[OriginField],
    choices: Choices,
    status: Curated,
) -> dict[str, str]:
    """Return what to tell about the new values that will not be saved, or nothing
    when all of them will."""
    staying = [
        name
        for name in fields
        if why_it_stays(record, name, choices, status) is not None
    ]
    if not staying:
        return {}
    one = len(staying) == 1
    return {
        "stays": (
            f"The {_listed(staying)} of this work {'stays' if one else 'stay'} as"
            f" {'it is' if one else 'they are'}, so yours"
            f" {'is' if one else 'are'} not saved. If your notes say that"
            f" {'it' if one else 'they'} changed, save the details again with"
            " everything else the same, and notes that do not."
        )
    }


def told_more(record: ArtworkRecord, choices: Choices, status: Curated) -> str:
    """Return what to do with a style or description that the source told only while
    saving."""
    told = "The source tells more about this result now."
    new: tuple[OriginField, ...] = ("style", "description")
    usable = [
        name for name in new if why_it_stays(record, name, choices, status) is None
    ]
    if not usable:
        return told
    return f"{told} To use its {' or '.join(usable)}, save the details again."


def _listed(names: Sequence[str]) -> str:
    """Return names as a sentence lists them."""
    if len(names) < 3:
        return " and ".join(names)
    return f"{', '.join(names[:-1])}, and {names[-1]}"
