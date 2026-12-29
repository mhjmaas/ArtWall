"""What the Curator says that the pages of the web tell about a work, checked against
those pages: each value needs the exact words that say so."""

from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import JsonValue

from artwall.artworks.origins import Origin, OriginField
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.curator.tools.references import reference_in
from artwall.curator.workbench import Workbench
from artwall.lookup.results.found_text import clean_line, parse_year
from artwall.lookup.web.found import ReadPage
from artwall.lookup.web.sites import site_of
from artwall.lookup.web.words import has_all_words, says

QUOTE_LENGTHS = range(3, 301)
# The length is told, and checked by hand: Pydantic would use up the tries of the tool.
QUOTE_LENGTH: dict[str, JsonValue] = {"minLength": 3, "maxLength": 300}
LONG_ENOUGH = "3 to 300 characters"


@dataclass(frozen=True)
class GivenFact:
    """What the Curator says that a page tells about the work."""

    value: str
    page: str
    quote: str


@dataclass(frozen=True)
class Fact:
    """What was checked: the value, and the page that says so."""

    value: str
    page: ReadPage

    @property
    def origin(self) -> Origin:
        return Origin("source", site_of(self.page.address), self.page.address)


def checked_facts(
    workbench: Workbench, given: dict[OriginField, GivenFact]
) -> tuple[dict[OriginField, Fact], list[str]]:
    """Return what the pages say, and what is wrong with the rest, all at once."""
    facts: dict[OriginField, Fact] = {}
    problems = []
    for name, fact in given.items():
        page = _page_read(workbench, fact.page)
        value = clean_line(fact.value)
        problem = _problem(name, value, fact.quote, page)
        if problem:
            problems.append(problem)
        elif page is not None:
            facts[name] = Fact(value, page)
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
        return f"The quote for the {name} has to have {LONG_ENOUGH}."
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
