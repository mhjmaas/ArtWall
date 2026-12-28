"""Searching Wikipedia for works of art by words, in three requests at most.

1. The full-text search finds articles, with their introductions.
2. Wikidata has the facts of what they are about, and tells which are works of art.
   Most articles that a search finds are not: artists, towns, songs.
3. One more has the names of the artists and the other things those refer to.

Only the English Wikipedia is searched, because it has the most articles about art.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    Fetch,
    answered,
    api_address,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.search import MAX_WORKS, works_of

SEARCHED_LANGUAGE = "en"
MAX_ARTICLES = 10
"""More than are returned, because many are not about a work of art."""


def site_of(sites: WikidataSites, language: str) -> str:
    """Return the address of the Wikipedia in a language."""
    return sites.wikipedia.replace("{language}", language)


def article_link(sites: WikidataSites, language: str, title: str) -> str:
    """Return the address of an article, for people."""
    return f"{site_of(sites, language)}/wiki/{quote(title.replace(' ', '_'), safe='')}"


async def search_wikipedia(
    fetch: Fetch, sites: WikidataSites, words: str
) -> list[dict[str, Any]]:
    """Return up to five works of art with an article that has the words, in the
    order of Wikipedia. The facts are from Wikidata, and the description is the
    introduction of the article."""
    found = await fetch(
        api_address(
            f"{site_of(sites, SEARCHED_LANGUAGE)}/w/api.php",
            action="query",
            generator="search",
            gsrsearch=words,
            gsrnamespace=0,
            gsrlimit=MAX_ARTICLES,
            prop="extracts|pageprops",
            ppprop="wikibase_item",
            exintro=1,
            explaintext=1,
            exlimit=MAX_ARTICLES,
        ),
        "search",
        usable=answered,
    )
    if not answered(found):
        raise unexpected("Wikipedia")
    # The pages come in another order than that of the search.
    pages = sorted(pages_of(found), key=_place)
    articles: dict[str, dict[str, Any]] = {}
    for page in pages:
        item = value_at(page, "pageprops", "wikibase_item")
        if isinstance(item, str):
            articles.setdefault(item, page)
    works = await works_of(fetch, sites, list(articles))
    return [
        {
            **work,
            **_introduction(articles[work["id"]]),
            "link": article_link(
                sites, SEARCHED_LANGUAGE, str(articles[work["id"]].get("title"))
            ),
        }
        for work in works[:MAX_WORKS]
    ]


def pages_of(answer: object) -> list[dict[str, Any]]:
    """Return the pages of an answer, which has none when nothing was found."""
    pages = value_at(answer, "query", "pages")
    if not isinstance(pages, list):
        return []
    return [page for page in pages if isinstance(page, dict)]


def _introduction(page: dict[str, Any]) -> dict[str, Any]:
    text = page.get("extract")
    told = {SEARCHED_LANGUAGE: text} if isinstance(text, str) else {}
    return {"description": text, "descriptions": told}


def _place(page: dict[str, Any]) -> int:
    index = page.get("index")
    return index if isinstance(index, int) else MAX_ARTICLES
