"""Asking the API of Wikidata, and of Wikipedia, which answers in the same way."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol
from urllib.parse import urlencode

from artwall.core.codes import told
from artwall.lookup.exceptions import SourceError


class Fetch(Protocol):
    """Returns the JSON at an address, in the turn and manner of the source, and
    keeps it for the next time when it is usable."""

    async def __call__(
        self, address: str, label: str, *, usable: Callable[[object], bool]
    ) -> object: ...


def api_address(api: str, **parameters: object) -> str:
    """Return the address of a request to the API."""
    return f"{api}?{urlencode({**parameters, 'format': 'json', 'formatversion': 2})}"


async def entities_of(
    fetch: Fetch,
    api: str,
    ids: list[str],
    props: str,
    label: str,
    *,
    articles: str = "",
    keep: bool = True,
) -> dict[str, Any]:
    """Return the items by their IDs, in one request. Articles names the Wikipedias of
    which it tells the titles too. The answer is not kept for the next time when told so,
    because it can be long."""
    which = (
        {"props": f"{props}|sitelinks", "sitefilter": articles}
        if articles
        else {"props": props}
    )
    answer = await fetch(
        api_address(api, action="wbgetentities", ids="|".join(ids), **which),
        label,
        usable=answered if keep else _not_kept,
    )
    entities = value_at(answer, "entities")
    if not isinstance(entities, dict):
        raise unexpected()
    return entities


def answered(answer: object) -> bool:
    """Tell whether Wikidata answered the question, rather than with an error."""
    return isinstance(answer, dict) and "error" not in answer


def _not_kept(_: object) -> bool:
    return False


def unexpected(who: str = "Wikidata") -> SourceError:
    """Tell that Wikidata, or a site like it, answered with an error, or with
    something else."""
    # They report faults of the moment in an answer that looks fine otherwise.
    return SourceError(
        "address",
        told("source-answer-unexpected", source=who),
        f"{who} did not answer as expected. Try again later.",
        temporary=True,
    )


def value_at(value: object, *path: str) -> object:
    """Return what is at a path of names, or None."""
    for name in path:
        value = value.get(name) if isinstance(value, dict) else None
    return value
