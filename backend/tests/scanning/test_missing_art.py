"""Artwork that disappears from the art root for a while, and what it gets back."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from support.artist_names import artists, call_artist
from support.client import ClientFactory, finish_setup, rescan
from support.copies import missing
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.files import describe_sunset, file_snapshot, make_image
from support.language_requests import speak

DAWN = "Albums/Dawn.jpg"
DETAILS: dict[str, Any] = {
    "title": "Mine",
    "artist": "Jan Étienne",
    "year": 1887,
    "style": "Cubism",
    "kind": "art",
    "description": "Ships that leave.",
    "tags": ["Regattas"],
    "collections": ["Top 10"],
}


def favorite(client: TestClient, relative_path: str) -> dict[str, Any]:
    """Make an artwork a Favorite, and return it."""
    artwork_id = detail(client, relative_path)["id"]
    response = client.put(f"/api/art/{artwork_id}/favorite", json={"favorite": True})
    assert response.status_code == 200, response.text
    return detail(client, relative_path)


def paths(client: TestClient, **filters: object) -> list[str]:
    items = client.get("/api/art", params=filters).json()["items"]
    return [item["relative_path"] for item in items]


def test_a_missing_folder_returns_with_everything(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """After several scans and a restart, and without its sidecar or the art root
    being touched."""
    describe_sunset(art_root, tags=["From the file"], collections=["Old"])
    away = art_root.with_name("away")
    make_image(art_root / "Stays.png", (9, 9, 9))
    with client_factory() as client:
        save(client, {**DETAILS, "tags": ["Regattas", "Sea"]})
        save(client, DETAILS)
        sunset = favorite(client, SUNSET)
        assert sunset["origins"]["tags"] == {"Regattas": {"type": "user"}}
        before = file_snapshot(art_root)

        (art_root / "Albums").rename(away)
        assert [one["title"] for one in rescan(client)["items"]] == ["Stays"]
        make_image(art_root / "Another.png", (8, 8, 8))
        rescan(client)
        assert missing(client) == (3, 0)
    with client_factory() as client:
        assert missing(client) == (3, 0)
        assert client.get(f"/api/art/{sunset['id']}").status_code == 404
        away.rename(art_root / "Albums")
        describe_sunset(art_root, title="Read again", tags=["Sea"])

        rescan(client)

        assert detail(client) == sunset
        assert missing(client) == (0, 0)
        assert paths(client, favorite=True) == [SUNSET]
    after = file_snapshot(art_root)
    changed = {name for name in before if before[name] != after.get(name)}
    assert changed == {"Albums/Sunset_One.json"}  # By this test.


def test_missing_artwork_shows_nowhere(client: TestClient, art_root: Path) -> None:
    save(client, DETAILS)
    favorite(client, SUNSET)
    (art_root / "Albums" / "Sunset_One.jpg").rename(art_root.with_name("away.jpg"))

    assert rescan(client)["total"] == 2

    assert client.get("/api/scan/status").json()["count"] == 2
    options = client.get("/api/art/options").json()
    assert options["favorites"]["count"] == 0
    assert "Regattas" not in {one["name"] for one in options["tags"]}
    assert {one["name"]: one["count"] for one in options["kinds"]}["art"] == 0
    for filters in ({"favorite": True}, {"q": "Mine"}, {"tag": "Regattas"}):
        assert paths(client, **filters) == []
    found = {
        client.get("/api/art/random").json()["artwork"]["relative_path"]
        for _ in range(20)
    }
    assert SUNSET not in found
    assert client.get("/api/folders").json()["folders"][0]["count"] == 2


def test_a_file_that_was_renamed_while_it_was_missing_is_known_by_its_content(
    client: TestClient, art_root: Path
) -> None:
    save(client, DETAILS, BLUE_RAY)
    blue = favorite(client, BLUE_RAY)
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)
    away.rename(art_root / "Renamed.png")

    rescan(client)

    # A link to where it was finds it.
    returned = client.get("/api/art/position", params={"id": blue["id"]}).json()["id"]
    found = client.get(f"/api/art/{returned}").json()
    assert found["relative_path"] == "Renamed.png"
    assert found["favorite"] is True
    for name in ("title", "artist", "year", "tags", "collections", "origins"):
        assert found[name] == blue[name]
    assert missing(client) == (0, 0)


def test_other_art_at_the_same_path_gets_nothing(
    client: TestClient, art_root: Path
) -> None:
    """And the first one gets its own details back, also when it is put back over the
    other one, which is the one that is missing then."""
    save(client, DETAILS, BLUE_RAY)
    blue = favorite(client, BLUE_RAY)
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)
    make_image(art_root / BLUE_RAY, (200, 1, 1))
    rescan(client)
    other = detail(client, BLUE_RAY)
    assert (other["title"], other["favorite"]) == ("Blue Ray", False)
    save(client, {"title": "The other one"}, BLUE_RAY)
    assert missing(client) == (1, 0)

    away.replace(art_root / BLUE_RAY)
    rescan(client)

    assert detail(client, BLUE_RAY) == blue
    assert missing(client) == (1, 0)
    make_image(art_root / BLUE_RAY, (200, 1, 1))
    # A change of a file that is there keeps its details, unless what it holds now
    # went missing from there.
    rescan(client)
    assert detail(client, BLUE_RAY)["title"] == "The other one"


def test_an_edit_of_a_work_that_just_went_missing_is_refused(
    client: TestClient, art_root: Path
) -> None:
    """And told, so that the form keeps what was typed. What was saved stays."""
    blue = save(client, {"title": "Mine"}, BLUE_RAY)
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)

    address = f"/api/art/{blue['id']}"
    assert client.patch(address, json={"title": "Too late"}).status_code == 404
    favorite_address = f"{address}/favorite"
    assert client.put(favorite_address, json={"favorite": True}).status_code == 404

    away.rename(art_root / BLUE_RAY)
    rescan(client)
    assert detail(client, BLUE_RAY) == blue


def test_an_art_root_that_goes_after_some_of_its_art_loses_nothing(
    client: TestClient, art_root: Path
) -> None:
    """The scan that finds no art at all leaves the wall and what is missing."""
    finish_setup(client)
    blue = favorite(client, BLUE_RAY)
    sunset = favorite(client, SUNSET)
    lent_out, away = art_root.with_name("lent.png"), art_root.with_name("away")
    (art_root / BLUE_RAY).rename(lent_out)
    rescan(client)
    art_root.rename(away)
    for makes_empty in (False, True):
        if makes_empty:
            art_root.mkdir()
        assert client.post("/api/rescan").status_code == 400
        assert missing(client) == (1, 0)
        assert sorted(paths(client)) == [DAWN, SUNSET]

    art_root.rmdir()
    away.rename(art_root)
    lent_out.rename(art_root / BLUE_RAY)
    rescan(client)

    assert (detail(client, BLUE_RAY), detail(client, SUNSET)) == (blue, sunset)
    assert missing(client) == (0, 0)


def test_the_artist_of_a_missing_work_follows_a_switch(
    client: TestClient, art_root: Path
) -> None:
    """Nobody else has them, so the names wait with the work."""
    save(client, {"artist": "Hieronymus Bosch"}, BLUE_RAY)
    call_artist(client, "Hieronymus Bosch", nl="Jheronimus Bosch")
    away = art_root.with_name("away.png")
    (art_root / BLUE_RAY).rename(away)
    rescan(client)
    assert artists(client) == {None: 2}
    speak(client, "nl")
    rescan(client)

    away.rename(art_root / "Moved.png")
    rescan(client)

    assert detail(client, "Moved.png")["artist"] == "Jheronimus Bosch"
    speak(client, "en")
    assert detail(client, "Moved.png")["artist"] == "Hieronymus Bosch"
