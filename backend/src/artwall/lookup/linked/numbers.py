"""Finding the items of many works of museums by the numbers that they have there."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from artwall.lookup.asking.client import SourceClient
from artwall.lookup.linked.items import AT_ONCE, Item, items_by_id
from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.wikidata.asking import (
    answered,
    api_address,
    unexpected,
    value_at,
)
from artwall.lookup.wikidata.numbers import NumberThere

MOST_IN_A_SEARCH = 50
"""As many as Wikidata has details of in the request after it."""
LONGEST_SEARCH = 2_500
"""In characters. The search of Wikidata has a limit of 300 for words, but answered one
of 2,991 for 229 numbers, tried on 2026-12-29."""
_MOST_HITS = 500
"""As many as a search gives at once. A number can lead to more than one item."""


def bundles_of(numbers: Iterable[NumberThere]) -> list[list[NumberThere]]:
    """Return the numbers in bundles that fit in a search each."""
    bundles: list[list[NumberThere]] = []
    for number in dict.fromkeys(numbers):
        latest = bundles[-1] if bundles else []
        fits = len(latest) < MOST_IN_A_SEARCH and (
            len(_search_for([*latest, number])) <= LONGEST_SEARCH
        )
        if latest and fits:
            latest.append(number)
        else:
            bundles.append([number])
    return bundles


async def items_with_numbers(
    client: SourceClient, sites: WikidataSites, bundle: Sequence[NumberThere]
) -> dict[NumberThere, Item | None]:
    """Return the item with each number of a bundle, or None where there is none, or
    where two leave open which of them it is. Raises SourceError."""
    found = await client.fetch(
        api_address(
            f"{sites.wikidata}/w/api.php",
            action="query",
            list="search",
            srsearch=_search_for(bundle),
            srnamespace=0,
            srlimit=_MOST_HITS,
            srprop="",
        ),
        "search",
        usable=answered,
    )
    hits = value_at(found, "query", "search")
    if not isinstance(hits, list):
        raise unexpected()
    ids = [one for hit in hits if isinstance(one := value_at(hit, "title"), str)]
    items: dict[str, Item] = {}
    for start in range(0, len(ids), AT_ONCE):
        items |= await items_by_id(client, sites, ids[start : start + AT_ONCE])
    having: dict[str, list[Item]] = {}
    for item in {one["id"]: one for one in items.values()}.values():
        for name in {name.casefold() for name in item["numbers"]}:
            having.setdefault(name, []).append(item)

    def one_with(number: NumberThere) -> Item | None:
        those = having.get(_named(number).casefold(), [])
        return those[0] if len(those) == 1 else None

    return {number: one_with(number) for number in bundle}


def _search_for(numbers: Sequence[NumberThere]) -> str:
    return "haswbstatement:" + "|".join(map(_named, numbers))


def _named(number: NumberThere) -> str:
    return f"{number.prop}={number.number}"
