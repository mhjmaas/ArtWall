"""Test helpers that look up artworks in the fake museum."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image

from artwall.lookup.sources.source import FieldMapping, Source, WikidataSites
from support.fake_source import BEDROOM, Answer, Museum

PICTURE_PATH = "/pictures/6644/829f.jpg"
PROJECT_PAGE = "https://github.com/mhjmaas/ArtWall"
CONTACT = "art.lover@example.org"
CHICAGO = "art-institute-of-chicago"
NOWHERE = "http://127.0.0.1:9"
"""Where nothing answers, in place of Wikidata, so that no test ever calls it."""
NO_WIKIDATA = WikidataSites(NOWHERE, NOWHERE, NOWHERE)


def settings_with_pictures(museum: Museum, **changes: object) -> dict[str, Any]:
    """Return the settings of a source whose pictures the museum has as well."""
    settings = museum.settings(**changes)
    settings["fields"]["picture"] = f"{museum.base}/pictures/{{image_id}}.jpg"
    return settings


def picture(size: tuple[int, int] = (800, 600), kind: str = "JPEG") -> Answer:
    """Return an answer with a picture."""
    content = BytesIO()
    Image.new("RGB", size, (40, 90, 160)).save(content, format=kind)
    return Answer(content.getvalue(), headers={"Content-Type": "image/jpeg"})


def add_museum(client: TestClient, museum: Museum, **changes: object) -> str:
    """Store the museum as a source, and return its ID."""
    settings = settings_with_pictures(museum, **changes)
    response = client.post("/api/sources", json=settings)
    assert response.status_code == 201, response.text
    source_id: str = response.json()["id"]
    return source_id


def look_up(
    client: TestClient, source_id: str, words: str = "the bedroom"
) -> list[dict[str, Any]]:
    """Search a stored source, and return its results."""
    response = client.post(f"/api/sources/{source_id}/search", json={"words": words})
    assert response.status_code == 200, response.text
    results: list[dict[str, Any]] = response.json()["results"]
    return results


def find_bedroom(
    client: TestClient, museum: Museum, **changes: object
) -> dict[str, Any]:
    """Look up the one work of the museum, with other details if given."""
    museum.answers["/search"] = {"data": [{**BEDROOM, **changes}]}
    [found] = look_up(client, add_museum(client, museum))
    return found


def museum_source(museum: Museum, source_id: str = "museum") -> Source:
    """Return a source that the museum answers, as Artwall keeps it."""
    return Source(
        id=source_id,
        name="Museum",
        enabled=True,
        search_address=f"{museum.base}/search?q={{query}}",
        results_path="data",
        details_address="",
        fields=FieldMapping(title="title"),
    )


def set_contact(client: TestClient, address: str | None) -> dict[str, object]:
    """Store the contact address, or remove it."""
    response = client.put("/api/lookup/contact", json={"address": address})
    assert response.status_code == 200, response.text
    answer: dict[str, object] = response.json()
    return answer


def search_as_chicago(client: TestClient, museum: Museum) -> dict[str, str]:
    """Let the starting Art Institute ask the museum, and return its headers."""
    settings = museum.settings()
    response = client.put(f"/api/sources/{CHICAGO}", json={**settings, "name": "AIC"})
    assert response.status_code == 200, response.text
    look_up(client, CHICAGO, words=f"bedroom {len(museum.requests)}")
    headers: dict[str, str] = museum.requests[-1]["headers"]
    return headers


def listed(client: TestClient) -> dict[str, dict[str, object]]:
    """Return every source by its ID, as the page gets them."""
    sources = client.get("/api/sources").json()["sources"]
    return {source["id"]: source for source in sources}
