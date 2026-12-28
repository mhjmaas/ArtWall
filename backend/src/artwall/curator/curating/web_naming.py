"""The tool with which the Curator says what a work from the web is.

A web page is no record of a museum: its title is often not that of the work, and it can
show other works too. So each value comes with the page and the exact words that say so,
and Artwall checks that they are there. What passes becomes a result like that of any
source, for which the same rules hold.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Annotated

from fastapi.concurrency import run_in_threadpool
from pydantic import Field, JsonValue
from pydantic_ai import RunContext

from artwall.artworks.origins import Origin, OriginField
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.core.codes import told
from artwall.curator.curating.advice import LOOK_AT_BOTH, NOT_RECOGNIZED
from artwall.curator.curating.matching.confirmed import has_seen_both
from artwall.curator.curating.matching.web_titles import is_proven
from artwall.curator.curating.sources_of_title import search_named_title
from artwall.curator.curating.texts import listed
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED, NOT_THERE, Step
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.references import (
    UNKNOWN_REFERENCE,
    Reference,
    reference_in,
)
from artwall.curator.tools.searching import result_for_model
from artwall.curator.tools.web.reading import best_parts
from artwall.curator.web_task import Lead, Named
from artwall.curator.workbench import Workbench
from artwall.lookup.results.found_text import clean_line, parse_year, shortened
from artwall.lookup.results.result import SourceResult
from artwall.lookup.web.found import ReadPage
from artwall.lookup.web.sites import site_of, website
from artwall.lookup.web.words import has_all_words, says, words_in

QUOTE_LENGTHS = range(3, 301)
LOOK_FIRST = (
    f"Artwall did not recognize the user's work in this picture. {LOOK_AT_BOTH} Name"
    " the work only when it is the same."
)
CANNOT_LOOK = (
    f"{NOT_RECOGNIZED} So it cannot be a match. Use a lead with same_picture, or search"
    " again."
)
NO_PICTURE = "This lead has no picture that shows the work. Give one that has."
NOT_THE_SAME_PICTURE = "it did not recognize the work in the picture itself"
ONLY_ONE_SITE = (
    "only {site} gives this title. Another website that shows the work and has the same"
    " title would confirm it"
)
# After it said what a work is.
SAVE_CONFIRMED = (
    "Save the details with save_details, with this reference as result. When the work"
    " needs a description, rewrite it from this text, with the same reference as"
    " description_from, and only with what it says about this work."
)
SAVE_NOT_CONFIRMED = (
    "Save the details with save_details, with this reference as result and without a"
    " description. Artwall marks the match as not confirmed, because {why}."
)
SAVE_FROM_SOURCE = (
    "The sources have this work too, and one of their results shows the same picture."
    " Save the details with that result's reference instead of this one, since its"
    " record tells more: its date, style, and tags."
)
SOURCES_NOT_SAME = "The sources have no result with this picture under that title. "


TitlePage = Annotated[
    Reference, Field(description="The reference of the page that says so.")
]
Page = Annotated[
    Reference | None,
    Field(description="The page that says so. Leave it out for that of the title."),
]
# The length is told, and checked by hand: Pydantic would use up the tries of the tool.
_LENGTH: dict[str, JsonValue] = {"minLength": 3, "maxLength": 300}
_LONG_ENOUGH = "3 to 300 characters"
TitleQuote = Annotated[
    str,
    Field(
        json_schema_extra=_LENGTH,
        description=f"The exact words on that page that say so: {_LONG_ENOUGH}.",
    ),
]
Quote = Annotated[
    str | None,
    Field(
        json_schema_extra=_LENGTH,
        description=f"The exact words there: {_LONG_ENOUGH}. Leave them out when they"
        " are those of the title.",
    ),
]


@dataclass(frozen=True)
class _Given:
    """What the Curator says that a page tells about the work."""

    value: str
    page: str
    quote: str


@dataclass(frozen=True)
class _Fact:
    """What was checked: the value, and the page that says so."""

    value: str
    page: ReadPage

    @property
    def origin(self) -> Origin:
        return Origin("source", site_of(self.page.address), self.page.address)


async def name_web_work(
    ctx: RunContext[Workbench],
    picture: Reference,
    title: str,
    title_page: TitlePage,
    title_quote: TitleQuote,
    artist: str | None = None,
    artist_page: Page = None,
    artist_quote: Quote = None,
    year: str | int | None = None,
    year_page: Page = None,
    year_quote: Quote = None,
) -> Answer:
    """Say what the work in a picture from the web is, after you read about it. Give the
    lead that shows the work as picture, and for each value the page and its exact words
    that say so. It returns the reference to save the details with."""
    workbench = ctx.deps
    lead = workbench.web.leads.get(reference_in(workbench, picture))
    if lead is None:
        raise RefusedError(NOT_THERE, UNKNOWN_REFERENCE)
    given: dict[OriginField, _Given] = {"title": _Given(title, title_page, title_quote)}
    if artist:
        given["artist"] = _Given(
            artist, artist_page or title_page, artist_quote or title_quote
        )
    if year:
        given["year"] = _Given(
            str(year), year_page or title_page, year_quote or title_quote
        )
    facts, problems = _checked(workbench, given)
    if problems:
        raise RefusedError(NOT_ACCEPTED, " ".join(problems))
    artwork_id = workbench.artwork_id
    recognized = (artwork_id, lead.picture) in workbench.recognized
    if not recognized:
        _refuse_unseen(workbench, lead)
    named = facts["title"]
    find = workbench.library.catalog.curators_art.find
    record = (
        await run_in_threadpool(find, artwork_id) if artwork_id and recognized else None
    )
    proven = record is not None and is_proven(
        workbench, record, named.value, named.page
    )
    site = site_of(named.page.address)
    result = _result(lead, facts, described=proven)
    [reference] = workbench.library.recent.remember(
        website(site),
        [result],
        origins={name: fact.origin for name, fact in facts.items()},
        picture_from=lead.site,
    )
    workbench.references.add(reference)
    workbench.web.named[reference] = Named(named.value, named.page, proven)
    if proven:
        what_next = SAVE_CONFIRMED
    else:
        why = ONLY_ONE_SITE.format(site=site) if recognized else NOT_THE_SAME_PICTURE
        what_next = SAVE_NOT_CONFIRMED.format(why=why)
    value: dict[str, object] = {
        **result_for_model(reference, result),
        "confirmed": proven,
        "next": what_next,
    }
    steps: tuple[Step, ...] = (_taken_from(facts),)
    # The sources hold the same work with a record of their own, which is searched for
    # by its title, and compared with the picture of the work of the task.
    found = await search_named_title(workbench, named.value)
    if found is not None:
        value["sources_with_title"] = found.value
        steps += found.steps
        if found.recognized:
            value["next"] = SAVE_FROM_SOURCE
        else:
            value["next"] = SOURCES_NOT_SAME + what_next
    return Answer(value, steps)


def _checked(
    workbench: Workbench, given: dict[OriginField, _Given]
) -> tuple[dict[OriginField, _Fact], list[str]]:
    """Return what the pages say, and what is wrong with the rest, all at once."""
    facts: dict[OriginField, _Fact] = {}
    problems = []
    for name, fact in given.items():
        page = _page_read(workbench, fact.page)
        value = clean_line(fact.value)
        problem = _problem(name, value, fact.quote, page)
        if problem:
            problems.append(problem)
        elif page is not None:
            facts[name] = _Fact(value, page)
    return facts, problems


def _page_read(workbench: Workbench, reference: str) -> ReadPage | None:
    web = workbench.web
    lead = web.leads.get(reference_in(workbench, reference))
    return web.read.get(lead.page.address) if lead and lead.page else None


def _problem(name: OriginField, value: str, quote: str, page: ReadPage | None) -> str:
    """Tell what is wrong with a value, or nothing."""
    if page is None:
        return (
            f"The page of the {name} is none that you read in this task. Read it first,"
            " with read_web_page."
        )
    if len(quote.strip()) not in QUOTE_LENGTHS:
        return f"The quote for the {name} has to have {_LONG_ENOUGH}."
    if not _is_on(page, quote):
        return (
            f"The quote for the {name} is not on that page. Give the exact words, as"
            " they stand there one after the other."
        )
    if name == "year":
        year = parse_year(value)
        if year is None or not re.search(rf"(?<!\d){year:04d}(?!\d)", quote):
            return "Give a year with four digits, which its quote has too."
        return ""
    if len(value) > MAX_LENGTHS[name]:
        return f"The {name} is too long. Give only the {name} itself."
    if not has_all_words(quote, value):
        return f"Not every word of the {name} is in its quote."
    return ""


def _is_on(page: ReadPage, quote: str) -> bool:
    captions = (one.caption for one in page.pictures if one.on_page)
    return any(says(text, quote) for text in (page.text, page.title, *captions))


def _refuse_unseen(workbench: Workbench, lead: Lead) -> None:
    """Refuse a picture in which Artwall did not recognize the work, unless the Curator
    looked at both."""
    if lead.picture is None:
        raise RefusedError(NOT_ACCEPTED, NO_PICTURE)
    artwork_id = workbench.artwork_id
    found = workbench.library.recent.get(lead.reference)
    if artwork_id and found and has_seen_both(workbench, artwork_id, found):
        return
    raise RefusedError(
        NOT_ACCEPTED, LOOK_FIRST if workbench.sees_pictures else CANNOT_LOOK
    )


def _result(
    lead: Lead, facts: dict[OriginField, _Fact], *, described: bool
) -> SourceResult:
    """Return the work as a source would have it."""
    title, artist, year = (facts.get(name) for name in ("title", "artist", "year"))
    assert title is not None  # It is the one that has to be given.
    page = title.page
    captions = [one.caption for one in page.pictures if says(one.caption, title.value)]
    text = best_parts(page.text, captions, words_in(title.value))
    return SourceResult(
        title=title.value,
        artist=artist.value if artist else None,
        year=parse_year(year.value) if year else None,
        style=None,
        description=shortened(text, MAX_LENGTHS["description"]) or None
        if described
        else None,
        tags=(),
        picture=lead.picture,
        link=page.address,
    )


def _taken_from(facts: dict[OriginField, _Fact]) -> Step:
    """Tell which website gave what, as the step that it took."""
    by_site: dict[str, list[str]] = {}
    for name, fact in facts.items():
        by_site.setdefault(site_of(fact.page.address), []).append(name)
    taken = [f"the {listed(names)} from {site}" for site, names in by_site.items()]
    return Step(
        told(
            "facts-taken",
            taken=[{"facts": names, "site": site} for site, names in by_site.items()],
        ),
        f"Took {listed(taken)}",
    )
