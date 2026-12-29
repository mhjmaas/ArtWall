"""Test helpers for orders for translations: works with a match from before, ordering
what they lack, and what becomes of them."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from support.client import BETWEEN_LOOKS
from support.edit_requests import detail
from support.fake_wikidata import Wikidata, in_wikipedia, item_id, text_value, work
from support.work_texts import stored_texts

Opened = Callable[[], AbstractContextManager[TestClient]]
"""Opens Artwall on the same data, also a second time."""

HARVEST, MILL, BRIDGE, QUAY = (
    f"Art/{name}.jpg" for name in ("Harvest", "Mill", "Bridge", "Quay")
)
"""Its sidecar tells that Hieronymus Bosch painted the quay, in English."""
PHOTO = "Photos/Beach.jpg"
CHICAGO = Origin(
    "source", "Art Institute of Chicago", "https://www.artic.edu/artworks/1"
)
THE_MET = Origin(
    "source", "The Met", "https://www.metmuseum.org/art/collection/search/2"
)
WIKIART = Origin(
    "source", "WikiArt", "https://www.wikiart.org/en/vincent-van-gogh/the-mill-1888"
)
RIJKSMUSEUM = Origin(
    "source", "Rijksmuseum", "https://www.rijksmuseum.nl/en/collection/object/4"
)
CLEVELAND = Origin(
    "source", "Cleveland Museum of Art", "https://clevelandart.org/art/5"
)
VAN_GOGH, BOSCH = "Q5582", "Q130531"


def at_wikidata(wikidata: Wikidata, item: str) -> Origin:
    return Origin("source", "Wikidata", f"{wikidata.base}/wiki/{item}")


def in_article(wikidata: Wikidata, language: str, title: str) -> Origin:
    page = title.replace(" ", "_")
    return Origin(
        "source", "Wikipedia", f"{wikidata.base}/{language}.wikipedia/wiki/{page}"
    )


def know(
    wikidata: Wikidata,
    item: str,
    english: str,
    dutch: str | None = None,
    artist: str | None = VAN_GOGH,
    articles: Mapping[str, str] | None = None,
    **numbers: str,
) -> None:
    """Have Wikidata know a painting, with its numbers at museums by property."""
    labels = {"en": english, **({"nl": dutch} if dutch else {})}
    claims = {prop: [text_value(number)] for prop, number in numbers.items()}
    if artist:
        claims["P170"] = [item_id(artist)]
    wikidata.items[item] = in_wikipedia(work(labels, **claims), **(articles or {}))


def match(
    client: TestClient,
    path: str,
    title: str,
    origin: Origin,
    artist: str | None = "Vincent van Gogh",
    *,
    confirmed: bool = True,
    **more: Any,
) -> None:
    """Have the Curator match a work, as it did before it kept names in every
    language."""
    fields: dict[Any, Any] = {"title": (title, origin)}
    if artist:
        fields["artist"] = (artist, origin)
    found = Curation(
        "curated", "Found it.", fields=fields, match_not_confirmed=not confirmed, **more
    )
    save_found(client, path, found)


def without_match(client: TestClient, path: str) -> None:
    """Have the Curator find no match for a work."""
    save_found(client, path, Curation("unable-to-match", "Found nothing."))


def save_found(client: TestClient, path: str, found: Curation) -> None:
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(detail(client, path)["id"], found)


def translations(client: TestClient) -> dict[str, Any]:
    """Return what is lacking and what is ordered."""
    answer = client.get("/api/translations")
    assert answer.status_code == 200, answer.text
    told: dict[str, Any] = answer.json()
    return told


def orders_in(told: dict[str, Any]) -> list[dict[str, Any]]:
    """Return how far the orders are, as far as the works go."""
    names = ("language", "works", "done", "waits_for")
    return [{name: one[name] for name in names} for one in told["orders"]]


def order(client: TestClient, language: str = "nl") -> dict[str, Any]:
    answer = client.post("/api/translations", json={"language": language})
    assert answer.status_code == 202, answer.text
    told: dict[str, Any] = answer.json()
    return told


def stop(client: TestClient) -> dict[str, Any]:
    answer = client.delete("/api/translations")
    assert answer.status_code == 200, answer.text
    told: dict[str, Any] = answer.json()
    return told


def until(check: Callable[[], object], timeout: float = 10) -> None:
    """Wait until something holds."""
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline, "It did not happen in time."
        time.sleep(BETWEEN_LOOKS)


def fetched(client: TestClient, language: str = "nl") -> dict[str, Any]:
    """Order what the works lack, and return what is told once that is done."""
    order(client, language)
    return finished(client)


def finished(client: TestClient) -> dict[str, Any]:
    until(lambda: not translations(client)["orders"])
    return translations(client)


def done_without_minutes(client: TestClient) -> dict[str, Any]:
    """Wait until nothing is ordered any more, and try the model again at once each time
    that it did not answer."""

    def done() -> bool:
        client.post("/api/curator/queue/try-again").raise_for_status()
        return not translations(client)["orders"]

    until(done, timeout=30)
    return translations(client)


def titles(client: TestClient, path: str) -> dict[str, tuple[str, str | None]]:
    """Return the titles of a work by language, each with the page that it is from."""
    return {
        language: (one.text, one.origin.link or one.origin.type)
        for language, one in stored_texts(client, "title", path).items()
    }


def shown(client: TestClient, path: str) -> tuple[str, str | None]:
    """Return the title and the artist that a work shows."""
    now = detail(client, path)
    return now["title"], now["artist"]


@contextmanager
def held(wikidata: Wikidata, during: Callable[[], None]) -> Iterator[list[int]]:
    """Do something while the first request to Wikidata waits for its answer. The list
    gets a number once it was done."""
    done: list[int] = []

    def answering(_: object) -> None:
        if not done:
            done.append(1)
            during()

    wikidata.before_answering = answering
    try:
        yield done
    finally:
        wikidata.before_answering = lambda _: None
