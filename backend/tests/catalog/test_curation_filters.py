"""External API tests for the style, kind, and curation status filters."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import Origins
from artwall.catalog.edit import ArtworkEdit, EditedFields
from artwall.catalog.snapshot import advance_snapshot
from support.edit_requests import SUNSET, detail

BLUE_RAY = "Albums/Nested/Blue-Ray.png"
COPY = "Albums/Copy.jpg"


def found(client: TestClient, **params: object) -> set[str]:
    """Return the paths that match, and check that the total agrees."""
    response = client.get("/api/art", params=params)
    assert response.status_code == 200, response.text
    page = response.json()
    paths = {item["relative_path"] for item in page["items"]}
    assert page["total"] == len(paths)
    return paths


def store(client: TestClient, relative_path: str, changes: EditedFields) -> None:
    """Store values the way the app saves them, without the checks of the form."""
    artwork_id = detail(client, relative_path)["id"]
    edit = ArtworkEdit(changes, Origins())
    assert client.app.state.catalog.save_edit(artwork_id, edit) is not None


def set_status(client: TestClient, relative_path: str, status: str) -> None:
    """Give an artwork a curation status, as only the Curator can."""
    catalog = client.app.state.catalog
    with sqlite3.connect(catalog.db_path, isolation_level=None) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "UPDATE artworks SET curation_status = ? WHERE relative_path = ?",
            (status, relative_path),
        )
        advance_snapshot(connection)
        connection.execute("COMMIT")


def options(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/art/options")
    assert response.status_code == 200
    result: dict[str, Any] = response.json()
    return result


def test_a_style_filter_ignores_letter_case_and_spaces(client: TestClient) -> None:
    store(client, SUNSET, {"style": "Impressionism"})
    store(client, BLUE_RAY, {"style": " impressionism  "})

    assert found(client, style="IMPRESSIONISM") == {SUNSET, BLUE_RAY}
    assert found(client, style="No style yet") == {COPY}
    assert found(client, style=["Cubism", "No style yet"]) == {COPY}
    assert found(client, style="Cubism") == set()


def test_styles_are_listed_only_with_works(client: TestClient) -> None:
    """Spellings of one style are one option. The edit form has every style."""
    every_style = options(client)["style_choices"]
    assert "Impressionism" in every_style
    assert options(client)["styles"] == [{"name": "No style yet", "count": 3}]

    store(client, SUNSET, {"style": "Impressionism"})
    store(client, COPY, {"style": "impressionism "})
    store(client, BLUE_RAY, {"style": "Tonalism"})

    assert options(client)["styles"] == [
        {"name": "Impressionism", "count": 2},
        {"name": "Tonalism", "count": 1},
    ]
    assert options(client)["style_choices"] == sorted(
        [*every_style, "Tonalism"], key=str.lower
    )


def test_kinds_and_statuses_are_alternatives_that_narrow_each_other(
    client: TestClient,
) -> None:
    """A kind comes from the folder's mark; a status from the Curator or a user."""
    mark = {"folder": "Albums/Nested", "kind": "art"}
    assert client.put("/api/folders/mark", json=mark).status_code == 200
    store(client, COPY, {"kind": "ai-image"})
    set_status(client, BLUE_RAY, "unable-to-match")

    assert found(client, kind="art") == {BLUE_RAY}
    assert found(client, kind=["art", "other"]) == {BLUE_RAY, SUNSET}
    assert found(client, status="not-curated") == {SUNSET}
    assert found(client, status="checked-by-you") == {COPY}
    assert found(client, status=["unable-to-match", "checked-by-you"]) == {
        BLUE_RAY,
        COPY,
    }
    assert found(client, kind="art", status="not-curated") == set()
    assert found(client, kind="art", status="unable-to-match") == {BLUE_RAY}


def test_unknown_kinds_and_statuses_are_refused(client: TestClient) -> None:
    for params in ({"kind": "painting"}, {"status": "done"}):
        for route in ("/api/art", "/api/art/random"):
            assert client.get(route, params=params).status_code == 422
        position = {**params, "id": detail(client)["id"]}
        assert client.get("/api/art/position", params=position).status_code == 422


def test_every_kind_and_status_is_an_option_in_order(client: TestClient) -> None:
    """Each counts the works with exactly that value, also when there are none."""

    def counts(group: str) -> list[tuple[str, int]]:
        return [(one["name"], one["count"]) for one in options(client)[group]]

    assert counts("kinds") == [("art", 0), ("ai-image", 0), ("other", 3)]
    assert counts("statuses") == [
        ("curated", 0),
        ("unable-to-match", 0),
        ("checked-by-you", 0),
        ("waiting", 0),
        ("not-curated", 3),
    ]

    store(client, COPY, {"kind": "art"})
    set_status(client, BLUE_RAY, "waiting")

    assert counts("kinds") == [("art", 1), ("ai-image", 0), ("other", 2)]
    assert counts("statuses") == [
        ("curated", 0),
        ("unable-to-match", 0),
        ("checked-by-you", 1),
        ("waiting", 1),
        ("not-curated", 1),
    ]


def test_a_style_narrows_the_other_filters_everywhere(client: TestClient) -> None:
    """Impressionism with the tag "landscape" is only what has both."""
    store(client, SUNSET, {"style": "Impressionism", "tags": ("landscape",)})
    store(client, COPY, {"style": "Impressionism"})
    store(client, BLUE_RAY, {"tags": ("Landscape",)})
    both = {"style": "Impressionism", "tag": "landscape"}

    assert found(client, **both) == {SUNSET}
    assert found(client, **both, q="copy") == set()
    chosen = client.get("/api/art/random", params=both).json()
    assert (chosen["artwork"]["relative_path"], chosen["position"]) == (SUNSET, 0)
    for path, position in ((SUNSET, 0), (COPY, None)):
        place = client.get(
            "/api/art/position", params={**both, "id": detail(client, path)["id"]}
        ).json()
        assert place["position"] == position


def test_saved_searches_hold_styles_kinds_and_statuses(client: TestClient) -> None:
    store(client, SUNSET, {"style": "Impressionism", "kind": "art"})
    store(client, COPY, {"style": "Impressionism"})
    predicate = {
        "name": "Impressionist art",
        "query": "",
        "folders": [],
        "collections": [],
        "artists": [],
        "years": [],
        "tags": [],
        "styles": ["impressionism"],
        "kinds": ["art", "ai-image"],
        "statuses": ["checked-by-you"],
    }
    assert client.post("/api/saved-searches", json=predicate).status_code == 201
    assert client.get("/api/saved-searches").json() == {"items": [predicate]}

    saved = "saved-search:Impressionist art"
    assert found(client, collection=saved) == {SUNSET}
    [option] = [
        one
        for one in options(client)["collections"]
        if one["name"] == predicate["name"]
    ]
    assert option["count"] == 1

    refused = {**predicate, "name": "Other", "kinds": ["painting"]}
    assert client.post("/api/saved-searches", json=refused).status_code == 422
    refused = {**predicate, "name": "Other", "statuses": ["done"]}
    assert client.post("/api/saved-searches", json=refused).status_code == 422
