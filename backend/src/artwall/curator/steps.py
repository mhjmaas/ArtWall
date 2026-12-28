"""What a task did, and why something did not work: as a code for users, and in English
for the Curator's model and log."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from artwall.core.codes import ToldCode, ToldError, codes_in, told


@dataclass(frozen=True)
class Step:
    """What a task did."""

    told: ToldCode
    text: str
    """The same in English, for the model and the log."""

    @property
    def failed(self) -> bool:
        """Whether it did not work, so that it is not shown as something that was
        done."""
        return self.told["code"] in codes_in("curator-failures")


def as_shown(step: Step) -> dict[str, object]:
    """Return a step for users who follow a task."""
    return {"told": step.told, "failed": step.failed}


@dataclass(frozen=True)
class Why:
    """Why something could not be done."""

    told: ToldCode
    text: str
    """The same in English, for the model and the log."""


CouldNot = Callable[[Why], Step]
"""Makes the step for something that could not be done, once it is known why."""


def why_of(error: ToldError) -> Why:
    """Return why, as an error tells it."""
    return Why(error.reason, str(error))


UNREADABLE = Why(told("picture-not-readable"), "The picture could not be read.")
TOO_SLOW = Why(told("took-too-long"), "It took too long.")
WIKIART_SPENT = Why(
    told("wikiart-spent"), "WikiArt was asked as often as it allows in an hour."
)

# What users hear when the model asks for something that does not exist, or saves what
# Artwall does not accept.
NOT_THERE = Step(
    told("asked-for-nothing-there"),
    "Asked for something that is not there, and tries another way",
)
NOT_ACCEPTED = Step(
    told("details-not-accepted"),
    "The details did not pass Artwall’s check, so the Curator corrects them",
)


def source_not_searched(source: str, why: Why) -> Step:
    """One source could not be searched."""
    return Step(
        told("source-not-searched", source=source, why=why.told),
        f"Could not search {source}: {why.text}",
    )


def sources_not_searched(why: Why) -> Step:
    """No source could be searched."""
    return Step(
        told("sources-not-searched", why=why.told),
        f"Could not search the sources: {why.text}",
    )


def works_not_listed(source: str, why: Why) -> Step:
    """One source could not list the works of an artist."""
    return Step(
        told("works-not-listed", source=source, why=why.told),
        f"Could not list works in {source}: {why.text}",
    )


def artist_not_listed(why: Why) -> Step:
    """The works of an artist could not be listed at all, or not be compared."""
    return Step(
        told("artist-not-listed", why=why.told),
        f"Could not list an artist’s works: {why.text}",
    )


def own_picture_not_looked_at(why: Why) -> Step:
    """The picture of a work of art of the user could not be looked at."""
    return Step(
        told("own-picture-not-looked-at", why=why.told),
        f"Could not look at a picture: {why.text}",
    )


def result_not_looked_at(why: Why) -> Step:
    """The picture of a result could not be looked at."""
    return Step(
        told("result-not-looked-at", why=why.told),
        f"Could not look at a found picture: {why.text}",
    )


def pictures_not_compared(why: Why) -> Step:
    """The picture of the user could not be compared with others."""
    return Step(
        told("pictures-not-compared", why=why.told),
        f"Could not compare pictures: {why.text}",
    )


def article_not_read(why: Why) -> Step:
    """Wikipedia could not tell about a work."""
    return Step(
        told("article-not-read", why=why.told),
        f"Could not read about this work in Wikipedia: {why.text}",
    )


def web_not_searched(why: Why) -> Step:
    """The web could not be searched."""
    return Step(
        told("web-not-searched", why=why.told),
        f"Could not search the web: {why.text}",
    )


def page_not_read(why: Why) -> Step:
    """A page of the web could not be read."""
    return Step(
        told("page-not-read", why=why.told), f"Could not read a page: {why.text}"
    )


def details_read(title: str) -> Step:
    """The details of a work of art of the user were read."""
    return Step(
        told("details-read", title=title) if title else told("untitled-details-read"),
        f"Read the details of {_work(title)}",
    )


def picture_looked_at(title: str) -> Step:
    """The picture of a work of art of the user was looked at."""
    return Step(
        told("picture-looked-at", title=title) if title else told("untitled-looked-at"),
        f"Looked at the picture of {_work(title)}",
    )


def details_saved(title: str) -> Step:
    """What was found for a work of art of the user was accepted."""
    return Step(
        told("details-saved", title=title) if title else told("untitled-details-saved"),
        f"Saved the details of {_work(title)}",
    )


def waits_for_wikiart(title: str) -> Step:
    """A work of art of the user needs WikiArt, whose hour is spent."""
    return Step(
        told("work-waits-for-wikiart", title=title)
        if title
        else told("untitled-waits-for-wikiart"),
        f"Saved nothing yet: {_work(title)} waits until WikiArt can be asked again",
    )


def result_looked_at(title: str | None, source: str) -> Step:
    """The picture of a result was looked at."""
    return Step(
        told("result-looked-at", title=title, source=source)
        if title
        else told("untitled-result-looked-at", source=source),
        f"Looked at the picture of {_result(title)} from {source}",
    )


def read_about(title: str | None, source: str) -> Step:
    """What a source tells about a result was read."""
    return Step(
        told("read-about", title=title, source=source)
        if title
        else told("read-about-untitled", source=source),
        f"Read about {_result(title)} in {source}",
    )


def nothing_more_about(title: str | None) -> Step:
    """Wikipedia has nothing about a result."""
    return Step(
        told("nothing-more-about", title=title)
        if title
        else told("nothing-more-about-untitled"),
        f"Found nothing more about {_result(title)} in Wikipedia",
    )


def _work(title: str) -> str:
    return f"“{title}”" if title else "a work without a title"


def _result(title: str | None) -> str:
    return f"“{title or 'a result'}”"
