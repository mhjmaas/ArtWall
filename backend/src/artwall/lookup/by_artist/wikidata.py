"""Listing the works of an artist that Wikidata knows.

1. A search by name gives the items that are called so. Others share an artist's name,
   such as portraits, so the artist is the first that works of art have as creator.
2. The full-text search gives the IDs of those works, 500 to a page. It is too busy
   every now and then, so it is asked again after a few seconds.
3. One request for each 50 has their details, about 20KB for every work. Only what a
   list needs of them is kept.
4. One more has the names of the styles and genres that they have most, and those of the
   artist in every language.
"""

from __future__ import annotations

import asyncio
import json
from collections import Counter

from pydantic import TypeAdapter, ValidationError
from typing_extensions import TypedDict

from artwall.languages.offered import ENGLISH
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.by_artist.listed import MAX_WORKS, NOTHING, Listed, same_artist
from artwall.lookup.results.result import NamedArtist
from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    answered,
    api_address,
    entities_of,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.items import (
    CREATOR,
    GENRE,
    MOVEMENT,
    own_details,
    referred_ids,
    unique,
)
from artwall.lookup.wikidata.names import ARTICLES, label_of, names_of
from artwall.lookup.wikidata.search import MAX_NAMES, ONLY_ART


class _Work(TypedDict):
    """What is kept of a work, with IDs for its styles and genres."""

    id: str
    title: str
    titles: dict[str, str]
    names: list[str]
    year: list[str]
    picture: list[str]
    link: str
    style: list[str]
    tags: list[str]


PAGE_SIZE = 500
"""As many IDs as the search gives at once."""
BATCH_SIZE = 50
"""As many works as Wikidata gives the details of at once."""
_WORKS = TypeAdapter(list[_Work])
BUSY_SECONDS = (2.0, 5.0, 10.0)
"""How long to wait each time that the search is too busy, before giving up."""
_MOST_NAMESAKES = 10


async def list_on_wikidata(
    client: SourceClient, sites: WikidataSites, artist: str
) -> Listed:
    """Return the artist's works, with the fields of Wikidata's mapping."""
    api = f"{sites.wikidata}/w/api.php"
    for artist_id, name in await artists_called(client, api, artist):
        ids, total = await page_of_works(client, api, artist_id, 0)
        if ids:
            break
    else:
        return NOTHING
    while len(ids) < min(total, MAX_WORKS):
        more, _ = await page_of_works(client, api, artist_id, len(ids))
        if not more:
            break
        ids += more
    ids = unique(ids)  # A work can move to another page meanwhile.
    works: list[_Work] = []
    for start in range(0, len(ids), BATCH_SIZE):
        batch = ids[start : start + BATCH_SIZE]
        works += await _details(client, sites, api, batch)
    names, artist = await _names(client, api, works, artist_id)
    return Listed(
        [
            {
                **work,
                "artist": name,
                "artists": [NamedArtist(id=artist_id, names=artist or {ENGLISH: name})],
                "style": [names.get(one, "") for one in work["style"]],
                "tags": [names.get(one, "") for one in work["tags"]],
            }
            for work in works
        ],
        total,
    )


async def artists_called(
    client: SourceClient, api: str, artist: str, language: str = ENGLISH
) -> list[tuple[str, str]]:
    """Return the IDs and names of the items with this name or alias in a language, or
    in those that Wikidata takes in its place, such as English."""
    answer = await client.fetch(
        api_address(
            api,
            action="wbsearchentities",
            search=artist,
            language=language,
            uselang=language,
            type="item",
            limit=_MOST_NAMESAKES,
        ),
        "artist search",
        usable=answered,
    )
    items = value_at(answer, "search")
    if not isinstance(items, list):
        raise unexpected()
    called = []
    for item in items:
        item_id, name = value_at(item, "id"), value_at(item, "match", "text")
        if (
            isinstance(item_id, str)
            and isinstance(name, str)
            and same_artist(name, artist)
        ):
            label = value_at(item, "label")
            called.append((item_id, label if isinstance(label, str) else name))
    return called


async def page_of_works(
    client: SourceClient, api: str, artist_id: str, start: int
) -> tuple[list[str], int]:
    """Return the IDs of a page of works by the artist, and how many works there
    are."""
    address = api_address(
        api,
        action="query",
        list="search",
        srsearch=f"haswbstatement:{CREATOR}={artist_id} {ONLY_ART}",
        srnamespace=0,
        srlimit=PAGE_SIZE,
        sroffset=start,
        srprop="",
    )
    answer = await client.fetch(address, "list", usable=answered)
    for seconds in BUSY_SECONDS:
        # It says so in the answer, not with a status as busy sources do.
        if "too-busy" not in str(value_at(answer, "error", "code")):
            break
        await asyncio.sleep(seconds)
        answer = await client.fetch(address, "list", usable=answered)
    hits = value_at(answer, "query", "search")
    total = value_at(answer, "query", "searchinfo", "totalhits")
    if not isinstance(hits, list) or not isinstance(total, int):
        raise unexpected()
    titles = [value_at(hit, "title") for hit in hits]
    return [one for one in titles if isinstance(one, str)], total


async def _details(
    client: SourceClient, sites: WikidataSites, api: str, ids: list[str]
) -> list[_Work]:
    """Return the works by their IDs, with IDs for their styles and genres."""
    kept_as = f"{sites.wikidata}/#works-in-a-list={'|'.join(ids)}"
    kept = await client.kept(kept_as, "json")
    if kept is not None:
        try:
            return _WORKS.validate_json(kept)
        except ValidationError:
            pass  # Damaged, so it is asked again.
    items = await entities_of(
        client.fetch,
        api,
        ids,
        "labels|claims",
        "details",
        articles=ARTICLES,
        keep=False,
    )
    try:
        works = _WORKS.validate_python(
            [
                {
                    **own_details(item, sites),
                    "style": referred_ids(item, MOVEMENT),
                    "tags": referred_ids(item, GENRE),
                }
                for one in ids
                if isinstance(item := items.get(one), dict) and "missing" not in item
            ]
        )
    except ValidationError:
        raise unexpected() from None
    await client.keep(kept_as, "json", json.dumps(works).encode())
    return works


async def _names(
    client: SourceClient, api: str, works: list[_Work], artist_id: str
) -> tuple[dict[str, str], dict[str, str]]:
    """Return the names of the styles and genres that the works have most, and those of
    the artist by language. Without a style or genre, there is no request for them, and
    so none for the artist."""
    counted = Counter(one for work in works for one in [*work["style"], *work["tags"]])
    most = [one for one, _ in counted.most_common(MAX_NAMES - 1)]
    if not most:
        return {}, {}
    items = await entities_of(
        client.fetch,
        api,
        sorted({artist_id, *most}),
        "labels",
        "names",
        articles=ARTICLES,
    )
    names = {one: label_of(item) for one, item in items.items()}
    return names, names_of(items.get(artist_id))
