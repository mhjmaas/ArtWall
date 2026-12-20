"""Saving values that were looked up, with the source as their origin."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.lookup import recent_results
from support.edit_requests import SUNSET, USER, detail, save
from support.fake_source import Museum
from support.lookup_requests import find_bedroom, look_up

MUSEUM = {
    "type": "source",
    "name": "Museum",
    "link": "https://museum.example/works/28560",
}


def test_found_values_keep_their_source(client: TestClient, museum: Museum) -> None:
    """One that the user changed is theirs, and so is one that nothing was said of."""
    found = find_bedroom(client, museum)
    reference = found["reference"]
    saved = save(
        client,
        {
            "title": "The Bedroom",
            "artist": "Vincent",
            "year": 1889,
            "style": "post-impressionism",
            "description": found["description"],
            "tags": ["Beds", "mine"],
            "found": {
                "title": reference,
                "artist": reference,
                "style": reference,
                "description": reference,
                "tags": {"Beds": reference, "mine": reference},
            },
        },
    )
    assert saved["style"] == "Post-Impressionism"
    origins = saved["origins"]
    for field in ("title", "style", "description"):
        assert origins[field] == MUSEUM
    assert (origins["artist"], origins["year"]) == (USER, USER)
    assert origins["tags"] == {"Beds": MUSEUM, "mine": USER}

    changed = save(client, {"title": "My bedroom"})["origins"]
    assert (changed["title"], changed["style"]) == (USER, MUSEUM)


def test_source_is_only_believed_with_a_reference(client: TestClient) -> None:
    """Without one that Artwall gave out, the value is the user's."""
    saved = save(client, {"title": "The Bedroom", "found": {"title": "made-up"}})
    assert saved["origins"]["title"] == USER
    artwork_id = detail(client)["id"]
    for found in (
        {"title": {"type": "source", "name": "Louvre"}},
        {"kind": "made-up"},
        ["title"],
        {"tags": ["beds"]},
    ):
        response = client.patch(
            f"/api/art/{artwork_id}", json={"title": "Other", "found": found}
        )
        assert response.status_code == 422
    nothing = client.patch(f"/api/art/{artwork_id}", json={"found": {"title": "x"}})
    assert nothing.status_code == 422


def test_found_style_joins_the_list(client: TestClient, museum: Museum) -> None:
    """Only one that was really found, and then it is there for other artworks."""
    found = find_bedroom(client, museum, style_title="Rinpa")
    artwork_id = detail(client)["id"]

    def refusal(**changes: Any) -> str:
        response = client.patch(f"/api/art/{artwork_id}", json=changes)
        assert response.status_code == 422
        message: str = response.json()["detail"][0]["msg"]
        return message

    reference = {"style": found["reference"]}
    from_list = "Choose a style from the list, or none."
    assert refusal(style="Rinpa") == from_list
    assert refusal(style="Other", found=reference) == from_list
    assert refusal(style="Rinpa", found={"style": "made-up"}).startswith(
        "This style was found too long ago."
    )

    saved = save(client, {"style": "Rinpa", "found": reference})
    assert (saved["style"], saved["origins"]["style"]) == ("Rinpa", MUSEUM)
    styles = [one["name"] for one in client.get("/api/art/options").json()["styles"]]
    assert "Rinpa" in styles
    other = save(client, {"style": "rinpa"}, "Albums/Nested/Blue-Ray.png")
    assert (other["style"], other["origins"]["style"]) == ("Rinpa", USER)


@pytest.mark.parametrize("field", ["title", "style"])
def test_renamed_source_keeps_the_name_it_had(
    client: TestClient, museum: Museum, field: str
) -> None:
    """The origin is what the user saw, also when the source is gone by then."""
    found = find_bedroom(client, museum)
    for source in client.get("/api/sources").json()["sources"]:
        client.delete(f"/api/sources/{source['id']}")
    saved = save(
        client, {field: found[field], "found": {field: found["reference"]}}, SUNSET
    )
    assert saved["origins"][field] == MUSEUM


@pytest.mark.parametrize(("limit", "value"), [("KEPT_SECONDS", -1), ("MAX_KEPT", 1)])
def test_references_do_not_last(
    client: TestClient,
    museum: Museum,
    monkeypatch: pytest.MonkeyPatch,
    limit: str,
    value: int,
) -> None:
    """After a while, or many results, what was found counts as the user's."""
    found = find_bedroom(client, museum)
    monkeypatch.setattr(recent_results, limit, value)
    source = client.get("/api/sources").json()["sources"][-1]
    look_up(client, source["id"])
    saved = save(
        client, {"title": "The Bedroom", "found": {"title": found["reference"]}}
    )
    assert saved["origins"]["title"] == USER
    assert client.get(found["picture_url"]).status_code == 404
