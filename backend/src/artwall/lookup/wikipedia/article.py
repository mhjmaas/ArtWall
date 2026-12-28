"""Finding the article of Wikipedia about a work that another source found.

It is never searched by title, which many works share. The source tells the item of
the work in Wikidata, or the item is found by the number that the work has at the
museum, and the item tells the articles about it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote

from artwall.lookup.found_text import clean_text, shortened
from artwall.lookup.result import SourceResult
from artwall.lookup.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    Fetch,
    answered,
    api_address,
    entities_of,
    unexpected,
    value_at,
)
from artwall.lookup.wikipedia.search import article_link, pages_of, site_of

LANGUAGES = ("en", "de", "fr", "nl", "es", "it")
"""The Wikipedias to look in, the first ones first."""
ENOUGH = 200
"""How many characters tell more than who painted it and when, as a stub does."""
MAX_TEXT = 6_000
"""How much of an article is read. What describes the work comes first."""

# The page of a work at a source, and the property of Wikidata with its ID there.
_PAGES = (
    (re.compile(r"https?://www\.artic\.edu/artworks/(\d+)(?:[/?#].*)?"), "P4610"),
    (
        re.compile(
            r"https?://www\.metmuseum\.org/art/collection/search/(\d+)(?:[/?#].*)?"
        ),
        "P3634",
    ),
    (
        re.compile(r"https?://www\.wikiart\.org/[a-z]{2}/([\w.()'-]+/[\w.()'-]+)"),
        "P6002",
    ),
)
_HEADING = re.compile(r"^(={2,6})\s*(.+?)\s*\1$")
_WITHOUT_PROSE = frozenset(
    (
        "see also",
        "references",
        "notes",
        "notes and references",
        "citations",
        "sources",
        "bibliography",
        "further reading",
        "external links",
        "siehe auch",
        "literatur",
        "einzelnachweise",
        "weblinks",
        "anmerkungen",
        "voir aussi",
        "notes et références",
        "références",
        "bibliographie",
        "liens externes",
        "articles connexes",
        "zie ook",
        "externe links",
        "externe link",
        "literatuur",
        "bronnen",
        "noten",
        "véase también",
        "referencias",
        "bibliografía",
        "enlaces externos",
        "note",
        "bibliografia",
        "voci correlate",
        "altri progetti",
        "collegamenti esterni",
    )
)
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
    link = unquote(result.link or "")
    for page, prop in _PAGES:
        if match := page.fullmatch(link):
            break
    else:
        return None
    found = await fetch(
        api_address(
            f"{sites.wikidata}/w/api.php",
            action="query",
            list="search",
            srsearch=f"haswbstatement:{prop}={match[1]}",
            srnamespace=0,
            srlimit=2,
            srprop="",
        ),
        "search",
        usable=answered,
    )
    hits = value_at(found, "query", "search")
    if not isinstance(hits, list):
        raise unexpected()
    # Two items would leave open which of them it is.
    title = value_at(hits[0], "title") if len(hits) == 1 else None
    return title if isinstance(title, str) else None


async def article_about(
    fetch: Fetch, sites: WikidataSites, item: str
) -> Article | None:
    """Return the first article about an item that tells more than a stub, or None."""
    entities = await entities_of(
        fetch, f"{sites.wikidata}/w/api.php", [item], "sitelinks", "details"
    )
    for language in LANGUAGES:
        title = value_at(entities, item, "sitelinks", f"{language}wiki", "title")
        if not isinstance(title, str):
            continue
        text = await _text_of(fetch, sites, language, title, item)
        if len(text) >= ENOUGH:
            return Article(
                title,
                language,
                shortened(text, MAX_TEXT),
                article_link(sites, language, title),
            )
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
        left_out = level if heading[2].lower() in _WITHOUT_PROSE else 0
        kept.append("")
    return clean_text("\n".join(kept))
