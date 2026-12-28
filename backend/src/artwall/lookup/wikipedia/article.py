"""Finding the article of Wikipedia about a work that another source found.

It is never searched by title, which many works share. The source tells the item of
the work in Wikidata, or the item is found by the number that the work has at the
museum, and the item tells the articles about it.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from artwall.artworks.search_text import searchable
from artwall.languages.words.together import in_all
from artwall.lookup.exceptions import SourceError
from artwall.lookup.results.found_text import clean_text, shortened
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    Fetch,
    answered,
    api_address,
    entities_of,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.numbers import item_with, number_at_museum
from artwall.lookup.wikipedia.search import article_link, pages_of, site_of

_log = logging.getLogger(__name__)

LANGUAGES = ("en", "de", "fr", "nl", "es", "it")
"""The Wikipedias to look in, the first ones first, after that of the language in which
somebody writes."""
ENOUGH = 200
"""How many characters tell more than who painted it and when, as a stub does."""
MAX_TEXT = 6_000
"""How much of an article is read. What describes the work comes first."""

_HEADING = re.compile(r"^(={2,6})\s*(.+?)\s*\1$")
_WITHOUT_PROSE = frozenset(map(searchable, in_all(lambda one: one.without_description)))
"""Sections that list other pages and books, in the languages that are read."""


@dataclass(frozen=True)
class Article:
    """What Wikipedia tells about a work."""

    title: str
    language: str
    text: str
    link: str


async def item_of(
    fetch: Fetch, sites: WikidataSites, result: SourceResult
) -> str | None:
    """Return the item of a result in Wikidata, or None when it is not known."""
    if result.wikidata_id:
        return result.wikidata_id
    number = number_at_museum(result.link or "")
    return await item_with(fetch, sites, number) if number else None


async def article_about(
    fetch: Fetch, sites: WikidataSites, item: str, first: str = LANGUAGES[0]
) -> Article | None:
    """Return the first article about an item that tells more than a stub, or None. That
    in the first language goes before all others, and when only that one fails, the others
    are read."""
    entities = await entities_of(
        fetch, f"{sites.wikidata}/w/api.php", [item], "sitelinks", "details"
    )
    failed: SourceError | None = None
    for language in dict.fromkeys((first, *LANGUAGES)):
        title = value_at(entities, item, "sitelinks", f"{language}wiki", "title")
        if not isinstance(title, str):
            continue
        try:
            text = await _text_of(fetch, sites, language, title, item)
        except SourceError as error:
            if language != first or first == LANGUAGES[0]:
                raise
            _log.warning("The Wikipedia in %r could not be read: %s", language, error)
            failed = error
            continue
        if len(text) >= ENOUGH:
            return Article(
                title,
                language,
                shortened(text, MAX_TEXT),
                article_link(sites, language, title),
            )
    if failed:
        raise failed
    return None


async def _text_of(
    fetch: Fetch, sites: WikidataSites, language: str, title: str, item: str
) -> str:
    """Return the prose of an article, or nothing when it is about something else."""
    answer = await fetch(
        api_address(
            f"{site_of(sites, language)}/w/api.php",
            action="query",
            titles=title,
            prop="extracts|pageprops",
            ppprop="wikibase_item",
            explaintext=1,
        ),
        "article",
        usable=answered,
    )
    if not answered(answer):
        raise unexpected("Wikipedia")
    for page in pages_of(answer):
        text = page.get("extract")
        if value_at(page, "pageprops", "wikibase_item") == item and isinstance(
            text, str
        ):
            return prose(text)
    return ""


def prose(text: str) -> str:
    """Return the text of an article without its headings, and without the sections
    that only list other pages and books."""
    kept: list[str] = []
    left_out = 0
    for line in text.splitlines():
        heading = _HEADING.match(line.strip())
        if heading is None:
            if not left_out:
                kept.append(line)
            continue
        level = len(heading[1])
        if left_out and level > left_out:
            continue  # A part of the section that is left out.
        left_out = level if searchable(heading[2]) in _WITHOUT_PROSE else 0
        kept.append("")
    return clean_text("\n".join(kept))
