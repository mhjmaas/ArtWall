"""The notes for the user: what the Curator wrote, with what Artwall adds."""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from artwall.curator.curating.checking import Checked, Work
from artwall.curator.curating.given import MAX_NOTES, Given
from artwall.curator.curating.questions import Unsettled
from artwall.curator.curating.texts import (
    MAX_REASON,
    MAX_SOURCE_NAME,
    fitted,
    listed,
    plain,
)
from artwall.lookup.found_text import shortened

# With two reasons, so that there is room for the notes themselves.
MAX_EACH_REASON = 100
# Of the sources that the notes name, so that there is room for the rest.
MOST_SOURCES = 3
WEB_IS_SPENT = (
    "The web searches for this month were used up, so this work is worth curating"
    " again."
)
OTHERS_NOT_CONFIRMED = (
    "A picture confirmed this match, but not the details that stay from an earlier one."
)
STILL_NOT_CONFIRMED = "The match from before stays, and is still not confirmed."


def notes_of(work: Work, given: Given, details: Checked, about: Unsettled) -> str:
    """Return the notes, with what Artwall says about another title before them, and
    what it adds after them. Only the notes themselves are shortened."""
    before = details.match.other_title if details.match else ""
    after = [*_added(work, given, details, about)]
    room = MAX_NOTES - sum(len(text) + 1 for text in (before, *after) if text)
    texts = [before, fitted(details.curation.notes, room), *after]
    return " ".join(text for text in texts if text)


def _added(
    work: Work, given: Given, details: Checked, about: Unsettled
) -> Iterator[str]:
    """Return what Artwall adds, as the user reads it."""
    why_no_style = about.why_no_style
    if about.not_confirmed and details.match and work.is_looked_up:
        yield details.match.not_confirmed or OTHERS_NOT_CONFIRMED
    elif about.not_confirmed:
        yield STILL_NOT_CONFIRMED
    if about.gives_up and about.recognized:
        why = plain(given.why_not_the_same or "")
        most = MAX_EACH_REASON if why and why_no_style else MAX_REASON
        why_no_style = fitted(why_no_style, most)
        yield _recognized(about.recognized[0].source.name, fitted(why, most))
    if about.silent:
        yield _did_not_answer(about.silent)
    if about.web == "spent":
        yield WEB_IS_SPENT
    if why_no_style:
        yield f"No style: {fitted(why_no_style, MAX_REASON)}"


def _recognized(source: str, why: str) -> str:
    """Tell that Artwall and the Curator disagree, so that the user can look."""
    told = "Artwall recognized the work in a picture from"
    disagrees = (
        f"but the Curator disagrees: {why}{'' if why[-1] in '.!?…' else '.'}"
        if why
        else "but the Curator found no clear match and gave no reason."
    )
    return f"{told} {shortened(source, MAX_SOURCE_NAME)}, {disagrees}"


def _did_not_answer(sources: Sequence[str]) -> str:
    """Tell that the work can be worth another run, briefly however many sources there
    are and whatever they are called."""
    names = [shortened(name, MAX_SOURCE_NAME) for name in sources[:MOST_SOURCES]]
    if len(sources) > MOST_SOURCES:
        names.append("others")
    return f"{listed(names)} did not answer, so this work is worth curating again."
