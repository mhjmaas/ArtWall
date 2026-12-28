"""Saving what a user changed about an artwork, through the API."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from support.client import ClientFactory
from support.edit_requests import SUNSET, USER, detail, save
from support.told_codes import refused_fields

BLUE_RAY = "Albums/Nested/Blue-Ray.png"
FILE = {"type": "file"}
YEAR = told("year-not-accepted", first=1, last=2100)
UNSHOWN = told("characters-not-shown")
DESCRIBED: dict[str, Any] = {
    "title": "Harbor",
    "artist": "Ada Painter",
    "year": 1888,
    "description": "A quiet harbor.",
    "tags": ["Sea", "dusk"],
    "collections": ["Harbors"],
}


@pytest.fixture
def client(art_root: Path, client_factory: ClientFactory) -> Iterator[TestClient]:
    """Serve a catalog in which one artwork has a sidecar with every field."""
    (art_root / SUNSET).with_suffix(".json").write_text(
        json.dumps(DESCRIBED), encoding="utf-8"
    )
    with client_factory() as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("field", "value", "stored"),
    [
        ("title", "  Boats  at\trest ", "Boats at rest"),
        ("artist", "Claude Monet", "Claude Monet"),
        ("artist", "  ", None),
        ("artist", None, None),
        ("year", 1890, 1890),
        ("year", None, None),
        ("style", "ukiyo-E", "Ukiyo-e"),
        ("kind", "ai-image", "ai-image"),
        ("description", "One.\r\n\r\nTwo. \n", "One.\n\nTwo."),
        ("description", "", None),
    ],
)
def test_each_field_is_saved_with_the_user_as_its_origin(
    client: TestClient, field: str, value: object, stored: object
) -> None:
    """What was not sent stays, and the artwork counts as checked."""
    before = detail(client)
    after = save(client, {field: value})
    # In which language it was saved is told beside it.
    texts = {**before["texts"], field: after["texts"].get(field)}
    assert after == {
        **before,
        "texts": {part: one for part, one in texts.items() if one},
        "title_language": after["texts"]["title"]["language"],
        field: stored,
        "curation_status": "checked-by-you",
        "origins": {**before["origins"], field: USER},
    }


def test_tags_and_collections_are_added_and_removed(client: TestClient) -> None:
    """Commas, colons, and line-like names are only text."""
    after = save(
        client,
        {
            "tags": ["Sea", "oil, on canvas", " SEA ", "  "],
            "collections": ["Museum: Boats, 1888"],
        },
    )
    assert after["tags"] == ["Sea", "oil, on canvas"]
    assert after["removed_tags"] == ["dusk"]
    assert after["origins"]["tags"] == {"Sea": FILE, "oil, on canvas": USER}
    assert after["collections"] == ["Museum: Boats, 1888"]
    for filters in (
        {"tag": "oil, on canvas"},
        {"collection": "sidecar:Museum: Boats, 1888"},
    ):
        assert client.get("/api/art", params=filters).json()["total"] == 1


def test_a_collection_keeps_the_spelling_that_it_has(client: TestClient) -> None:
    """Names that only differ in letter case or spaces are one collection."""
    after = save(client, {"collections": ["  harbors "]}, BLUE_RAY)
    assert after["collections"] == ["Harbors"]
    assert (
        client.get("/api/art", params={"collection": "sidecar:Harbors"}).json()["total"]
        == 2
    )


def test_an_untouched_kind_stays_unchosen(client: TestClient) -> None:
    """Folders may still decide about it, unlike about one that a user chose."""
    assert save(client, {"title": "Boats"})["origins"]["kind"] is None
    assert save(client, {"kind": "art"})["origins"]["kind"] == USER
    assert save(client, {"kind": "other"})["origins"]["kind"] == USER


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"title": " "}, {"title": told("title-missing")}),
        ({"title": None}, {"title": told("title-missing")}),
        ({"title": "x" * 501}, {"title": told("text-too-long", most=500)}),
        (
            {"title": "a\u0007b"},
            {"title": UNSHOWN},
        ),
        ({"title": "a\nb"}, {"title": UNSHOWN}),
        (
            {"title": "a\ud800"},
            {"title": UNSHOWN},
        ),
        ({"artist": 7}, {"artist": told("text-expected")}),
        ({"artist": "x" * 201}, {"artist": told("text-too-long", most=200)}),
        ({"year": 0}, {"year": YEAR}),
        ({"year": 2101}, {"year": YEAR}),
        (
            {"year": 1888.5},
            {"year": YEAR},
        ),
        (
            {"year": "1888"},
            {"year": YEAR},
        ),
        ({"year": True}, {"year": YEAR}),
        ({"style": "Doodles"}, {"style": told("style-not-in-list")}),
        ({"kind": "poster"}, {"kind": told("kind-not-accepted")}),
        (
            {"description": "x" * 10_001},
            {"description": told("text-too-long", most=10_000)},
        ),
        ({"tags": "sea"}, {"tags": told("names-expected")}),
        ({"tags": ["x" * 101]}, {"tags": told("name-too-long", most=100)}),
        ({"collections": [None]}, {"collections": told("text-expected")}),
        (
            {"tags": [str(n) for n in range(101)]},
            {"tags": told("too-many-names", most=100)},
        ),
        (
            {"title": "", "year": -3},
            {
                "title": told("title-missing"),
                "year": YEAR,
            },
        ),
        ({"favorite": True}, {"favorite": told("not-accepted")}),
    ],
)
def test_invalid_values_are_explained_for_each_field(
    client: TestClient, changes: dict[str, Any], expected: dict[str, ToldCode]
) -> None:
    """Nothing is saved as long as one field is not right."""
    artwork = detail(client)
    response = client.patch(
        f"/api/art/{artwork['id']}",
        # Not by the client itself, which refuses half characters.
        content=json.dumps(changes),
        headers={"Content-Type": "application/json"},
    )
    assert refused_fields(response) == expected
    assert detail(client) == artwork


def test_names_from_the_file_stay_whatever_they_are(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """A sidecar's odd names do not keep a user from adding another one."""
    odd = ["x" * 300, "bell\u0007", "two  spaces"]
    (art_root / SUNSET).with_suffix(".json").write_text(json.dumps({"tags": odd}))
    with client_factory() as client:
        stored = detail(client)["tags"]
        assert stored == ["x" * 300, "bell\u0007", "two spaces"]
        assert save(client, {"tags": [*stored, "new"]})["tags"] == [*stored, "new"]


def test_unknown_artwork_and_nothing_to_save(client: TestClient) -> None:
    """Both are errors that say so."""
    response = client.patch("/api/art/sha256:gone:gone.jpg", json={"title": "A"})
    assert response.status_code == 404
    assert response.json()["detail"] == told("artwork-not-found")
    response = client.patch(f"/api/art/{detail(client)['id']}", json={})
    assert response.status_code == 422
    assert response.json()["detail"] == told("nothing-to-save")


def test_edit_reaches_everything_without_a_rescan(client: TestClient) -> None:
    """Followers of the status hear of the new snapshot, not of another scan."""
    favorite = detail(client)["id"]
    client.put(f"/api/art/{favorite}/favorite", json={"favorite": True})
    status = client.get("/api/scan/status").json()
    assert status["snapshot"] == client.get("/api/art").json()["snapshot"]

    after = save(client, {"artist": "Étienne", "style": "Cubism", "year": 1905})

    assert (after["id"], after["favorite"]) == (favorite, True)
    now = client.get("/api/scan/status").json()
    assert now == {**status, "snapshot": status["snapshot"] + 1}
    options = client.get("/api/art/options").json()
    assert options["snapshot"] == now["snapshot"]
    styles = {one["name"]: one["count"] for one in options["styles"]}
    assert styles["Cubism"] == 1 and "Impressionism" not in styles
    assert "Étienne" in [one["name"] for one in options["artists"]]
    for filters in ({"q": "etienne"}, {"artist": "Étienne"}, {"year": "1900s"}):
        assert client.get("/api/art", params=filters).json()["total"] == 1
