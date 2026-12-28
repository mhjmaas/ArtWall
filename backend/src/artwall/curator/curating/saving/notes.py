"""What Artwall tells the user below the Curator's notes, about the run that made them."""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from artwall.core.codes import ToldCode, told
from artwall.curator.curating.saving.checking import Checked
from artwall.curator.curating.saving.given import Given
from artwall.curator.curating.saving.questions import Unsettled
from artwall.curator.curating.task_work import Work
from artwall.curator.curating.texts import MAX_REASON, MAX_SOURCE_NAME, fitted, plain
from artwall.curator.writing import as_written
from artwall.lookup.results.found_text import shortened

# Of the sources that did not answer, so that the sentence stays short.
MOST_SOURCES = 3


def artwalls_notes(
    work: Work, given: Given, details: Checked, about: Unsettled
) -> Iterator[ToldCode]:
    """Return what Artwall tells, in this order. A reason of the Curator is a value of
    its own, in the words of the Curator."""
    if details.match:
        yield from details.match.about_title
    if about.not_confirmed and details.match and work.is_looked_up:
        yield from details.match.not_confirmed or (
            told("earlier-details-not-confirmed"),
        )
    elif about.not_confirmed:
        yield told("earlier-match-not-confirmed")
    if about.gives_up and about.recognized:
        source = shortened(about.recognized[0].source.name, MAX_SOURCE_NAME)
        why = plain(given.why_not_the_same or "")
        why = fitted(as_written(why, details.curation.language), MAX_REASON)
        yield (
            told("curator-disagrees", source=source, why=why)
            if why
            else told("curator-disagrees-without-reason", source=source)
        )
    if about.silent:
        yield _silent(about.silent)
    if about.web == "spent":
        yield told("web-searches-were-spent")
    if about.why_no_style:
        yield told("no-style-fits", why=fitted(about.why_no_style, MAX_REASON))


def _silent(sources: Sequence[str]) -> ToldCode:
    """Tell that the work can be worth another run, briefly however many sources there
    are and whatever they are called."""
    names = [shortened(name, MAX_SOURCE_NAME) for name in sources[:MOST_SOURCES]]
    if len(sources) > MOST_SOURCES:
        return told("many-sources-silent", sources=names)
    return told("sources-silent", sources=names)
