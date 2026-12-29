"""Style, kind, curation status, notes, and origins: storage and API shape."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin, OriginField, Origins
from artwall.artworks.texts import Text
from artwall.catalog.saving.edit import ArtworkEdit, EditedFields
from artwall.catalog.saving.texts import TEXT_FIELDS
from support.client import ClientFactory, rescan
from support.files import make_image

SUNSET = "Albums/Sunset_One.jpg"
BLUE_RAY = "Albums/Nested/Blue-Ray.png"
FILE = {"type": "file"}
USER = {"type": "user"}
MUSEUM = Origin("source", "Museum of Boats", "https://boats.example/works/7")
MUSEUM_PAYLOAD = {
    "type": "source",
    "name": "Museum of Boats",
    "link": "https://boats.example/works/7",
}
IMPORTED: dict[str, Any] = {
    "title": "Imported title",
    "artist": "Ada Painter",
    "year": 1888,
    "description": "A quiet harbor.",
    "tags": ["Sea", "dusk"],
    "collections": ["Harbors", "Seascapes"],
}
NEW_FIELDS = {
    "style",
    "kind",
    "curation_status",
    "curators_notes",
    "origins",
    "removed_tags",
    "removed_collections",
}


@pytest.fixture
def client(art_root: Path, client_factory: ClientFactory) -> Iterator[TestClient]:
    """Serve a catalog in which one artwork has a sidecar with every field."""
    (art_root / SUNSET).with_suffix(".json").write_text(
        json.dumps(IMPORTED), encoding="utf-8"
    )
    with client_factory() as test_client:
        yield test_client


def _detail(client: TestClient, relative_path: str = SUNSET) -> dict[str, Any]:
    items = client.get("/api/art").json()["items"]
    item = next(item for item in items if item["relative_path"] == relative_path)
    response = client.get(f"/api/art/{item['id']}")
    assert response.status_code == 200
    detail: dict[str, Any] = response.json()
    return detail


def _save(
    client: TestClient,
    changes: EditedFields,
    origins: Origins | None = None,
    relative_path: str = SUNSET,
) -> dict[str, Any]:
    """Save an edit the way the app does, and return what the API tells after it."""
    artwork_id = _detail(client, relative_path)["id"]
    origins = origins or Origins()
    texts = {
        part: {"en": Text(str(changes.get(part)), origins.fields[part])}
        for part in TEXT_FIELDS
        if part in origins.fields
    }
    edit = ArtworkEdit(changes, origins, texts=texts)
    assert client.app.state.catalog.save_edit(artwork_id, edit) is not None
    return _detail(client, relative_path)


def test_first_scan_names_the_file_as_the_origin_of_its_values(
    client: TestClient,
) -> None:
    """Scanned artwork is not curated, and only has origins for what it has."""
    detail = _detail(client)
    assert detail["style"] is None
    assert detail["kind"] == "other"
    assert detail["curation_status"] == "not-curated"
    assert detail["curators_notes"] is None
    assert detail["removed_tags"] == detail["removed_collections"] == []
    assert detail["origins"] == {
        "title": FILE,
        "artist": FILE,
        "year": FILE,
        "style": None,
        "kind": None,
        "description": FILE,
        "tags": {"Sea": FILE, "dusk": FILE},
        "collections": {"Harbors": FILE, "Seascapes": FILE},
    }

    bare = _detail(client, BLUE_RAY)["origins"]
    assert bare["title"] == FILE
    assert bare["artist"] is bare["year"] is bare["description"] is None
    assert bare["tags"] == bare["collections"] == {}


def test_wall_batches_leave_the_new_fields_out(client: TestClient) -> None:
    """The wall has no use for them, and they would make every batch larger."""
    _save(client, {"style": "Impressionism"})

    for item in client.get("/api/art").json()["items"]:
        assert NEW_FIELDS.isdisjoint(item)
    assert NEW_FIELDS.isdisjoint(client.get("/api/art/random").json()["artwork"])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "Boats"),
        ("artist", "Claude Monet"),
        ("year", 1890),
        ("style", "Impressionism"),
        ("kind", "art"),
        ("description", "Boats at rest."),
    ],
)
@pytest.mark.parametrize(
    ("origin", "expected"),
    [
        (None, USER),
        (MUSEUM, MUSEUM_PAYLOAD),
        (Origin("curator"), {"type": "curator"}),
    ],
)
def test_edit_stores_a_value_with_its_origin(
    client: TestClient,
    field: OriginField,
    value: str | int,
    origin: Origin | None,
    expected: dict[str, str],
) -> None:
    """The user is the origin of a change, unless the edit names another one."""
    before = _detail(client)

    after = _save(
        client, {field: value}, Origins(fields={field: origin}) if origin else None
    )

    assert after[field] == value
    assert after["curation_status"] == "checked-by-you"
    assert after["origins"] == {**before["origins"], field: expected}


def test_cleared_value_has_the_user_as_its_origin(client: TestClient) -> None:
    """That tells it from a value that nobody has filled in yet."""
    after = _save(client, {"artist": None, "year": None, "description": None})

    assert after["artist"] is after["year"] is after["description"] is None
    for field in ("artist", "year", "description"):
        assert after["origins"][field] == USER


def test_saving_an_unchanged_value_keeps_its_origin(client: TestClient) -> None:
    """A user who leaves a value alone did not provide it."""
    origins = _detail(client)["origins"]

    after = _save(client, {"artist": "Ada Painter", "style": None, "tags": ("Sea",)})

    assert after["origins"]["artist"] == FILE
    assert after["origins"]["style"] is None
    assert after["origins"]["tags"] == {"Sea": origins["tags"]["Sea"]}


def test_each_tag_and_collection_has_its_own_origin(client: TestClient) -> None:
    """Added names get an origin, kept ones keep theirs, removed ones are remembered."""
    after = _save(
        client,
        {"tags": ("Sea", "boats", "oil"), "collections": ("Seascapes", "Summer")},
        Origins(tags={"boats": MUSEUM}, collections={"Summer": Origin("curator")}),
    )

    assert after["tags"] == ["Sea", "boats", "oil"]
    assert after["origins"]["tags"] == {
        "Sea": FILE,
        "boats": MUSEUM_PAYLOAD,
        "oil": USER,
    }
    assert after["origins"]["collections"] == {
        "Seascapes": FILE,
        "Summer": {"type": "curator"},
    }
    assert after["removed_tags"] == ["dusk"]
    assert after["removed_collections"] == ["Harbors"]


def test_removed_name_is_forgotten_when_the_user_adds_it_again(
    client: TestClient,
) -> None:
    """Names that only differ in letter case or spaces are the same one, which is
    spelled as the lists do."""
    _save(client, {"tags": (), "collections": ()})
    after = _save(client, {"tags": (" DUSK",), "collections": ("harbors",)})

    assert after["removed_tags"] == ["Sea"]
    assert after["removed_collections"] == ["Seascapes"]
    assert after["origins"]["tags"] == {"dusk": USER}

    respelled = _save(client, {"tags": ("dusk", "Dusk")})
    assert respelled["tags"] == ["dusk"]
    assert respelled["removed_tags"] == ["Sea"]


def test_new_fields_survive_rescans_changed_bytes_renames_and_moves(
    client: TestClient, art_root: Path
) -> None:
    """They follow the artwork like its title does, and no sidecar replaces them."""
    edited = _save(
        client,
        {
            "artist": None,
            "style": "Impressionism",
            "kind": "art",
            "tags": ("Sea", "boats"),
            "collections": ("Harbors",),
        },
        Origins(fields={"style": MUSEUM}, tags={"boats": Origin("curator")}),
    )
    kept = NEW_FIELDS | {"title", "artist", "tags", "collections", "description"}

    def assert_kept(relative_path: str) -> None:
        rescan(client)
        detail = _detail(client, relative_path)
        assert {field: detail[field] for field in kept} == {
            field: edited[field] for field in kept
        }

    (art_root / SUNSET).with_suffix(".json").write_text(
        json.dumps({**IMPORTED, "artist": "Changed"}), encoding="utf-8"
    )
    assert_kept(SUNSET)
    make_image(art_root / SUNSET, (1, 2, 3))
    assert_kept(SUNSET)
    (art_root / SUNSET).rename(art_root / "Albums" / "Renamed.jpg")
    assert_kept("Albums/Renamed.jpg")
    (art_root / "Other").mkdir()
    (art_root / "Albums" / "Renamed.jpg").rename(art_root / "Other" / "Moved.jpg")
    assert_kept("Other/Moved.jpg")


def test_edit_reaches_search_filters_and_options_without_a_scan(
    client: TestClient,
) -> None:
    """Whatever is kept for a snapshot is worked out again after an edit."""
    before = client.get("/api/art/options").json()
    assert client.get("/api/art/sections").json()["snapshot"] == before["snapshot"]
    commit = client.get("/api/scan/status").json()["committed_at"]

    _save(
        client,
        {"title": "Étretat", "artist": "Claude Monet", "year": 1605, "tags": ("oil",)},
    )

    options = client.get("/api/art/options").json()
    assert options["snapshot"] != before["snapshot"]
    assert client.get("/api/art/sections").json()["snapshot"] == options["snapshot"]
    assert [tag["name"] for tag in options["tags"]] == ["oil"]
    assert "Claude Monet" in [artist["name"] for artist in options["artists"]]
    for filters in (
        {"q": "etretat"},
        {"artist": "claude monet"},
        {"year": "1600s"},
        {"tag": "Oil"},
    ):
        assert client.get("/api/art", params=filters).json()["total"] == 1
    assert client.get("/api/art", params={"tag": "dusk"}).json()["total"] == 0
    # The art itself was not looked at.
    assert client.get("/api/scan/status").json()["committed_at"] == commit


def test_edit_keeps_the_artwork_id_favorite_and_place(client: TestClient) -> None:
    """An edit is about the words, not about which artwork it is."""
    artwork_id = _detail(client)["id"]
    client.put(f"/api/art/{artwork_id}/favorite", json={"favorite": True})
    order = [item["id"] for item in client.get("/api/art").json()["items"]]

    after = _save(client, {"title": "Another title"})

    assert after["id"] == artwork_id
    assert after["favorite"] is True
    assert [item["id"] for item in client.get("/api/art").json()["items"]] == order


def test_edit_of_an_unknown_artwork_changes_nothing(client: TestClient) -> None:
    """There is nothing to save it with."""
    before = client.get("/api/art").json()

    edit = ArtworkEdit({"title": "Nobody"})
    assert client.app.state.catalog.save_edit("sha256:gone:gone.jpg", edit) is None

    assert client.get("/api/art").json() == before
