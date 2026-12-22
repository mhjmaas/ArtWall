"""Artwork that disappears from the art root for a while, and what it gets back."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.files import describe_sunset, file_snapshot, make_image

COPY = "Albums/Copy.jpg"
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


def missing(client: TestClient) -> int:
    """Return how many works are missing, as open pages hear it."""
    count: int = client.get("/api/scan/status").json()["missing"]
    return count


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
        assert missing(client) == 3
    with client_factory() as client:
        assert missing(client) == 3
        assert client.get(f"/api/art/{sunset['id']}").status_code == 404
        away.rename(art_root / "Albums")
        describe_sunset(art_root, title="Read again", tags=["Sea"])

        rescan(client)

        assert detail(client) == sunset
        assert missing(client) == 0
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
    assert missing(client) == 0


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
    assert missing(client) == 1

    away.replace(art_root / BLUE_RAY)
    rescan(client)

    assert detail(client, BLUE_RAY) == blue
    assert missing(client) == 1
    make_image(art_root / BLUE_RAY, (200, 1, 1))
    # A change of a file that is there keeps its details, unless what it holds now
    # went missing from there.
    rescan(client)
    assert detail(client, BLUE_RAY)["title"] == "The other one"


def test_one_of_two_copies_returns_to_its_own_details(
    client: TestClient, art_root: Path
) -> None:
    copy = favorite(client, COPY)
    away = art_root.with_name("away.jpg")
    (art_root / COPY).rename(away)
    rescan(client)
    assert detail(client, SUNSET)["favorite"] is False
    away.rename(art_root / "Elsewhere.jpg")

    rescan(client)

    assert detail(client, "Elsewhere.jpg")["favorite"] is True
    assert detail(client, SUNSET)["favorite"] is False
    assert client.get("/api/art/position", params={"id": copy["id"]}).json()["id"]
    assert missing(client) == 0


def test_a_copy_that_moves_to_the_path_of_a_missing_one_keeps_its_own_details(
    client: TestClient, art_root: Path
) -> None:
    """It is there, so it goes before the one that is missing, which can still return
    to the place that the copy left."""
    favorite(client, COPY)
    save(client, {"title": "The missing one"}, SUNSET)
    (art_root / SUNSET).unlink()
    rescan(client)
    (art_root / COPY).rename(art_root / SUNSET)

    rescan(client)

    assert detail(client, SUNSET)["favorite"] is True
    assert missing(client) == 1
    (art_root / SUNSET).rename(art_root / COPY)
    rescan(client)
    (art_root / COPY).rename(art_root / SUNSET)
    rescan(client)
    assert detail(client, SUNSET)["favorite"] is True
    (art_root / COPY).write_bytes((art_root / SUNSET).read_bytes())
    rescan(client)
    assert detail(client, COPY)["title"] == "The missing one"
    assert missing(client) == 0


def test_a_copy_returns_to_its_path_as_the_other_one_moves(
    client: TestClient, art_root: Path
) -> None:
    favorite(client, COPY)
    away = art_root.with_name("away.jpg")
    (art_root / SUNSET).rename(away)
    rescan(client)
    (art_root / COPY).rename(art_root / "Moved.jpg")
    away.rename(art_root / SUNSET)

    rescan(client)

    assert detail(client, "Moved.jpg")["favorite"] is True
    assert detail(client, SUNSET)["favorite"] is False
    assert missing(client) == 0


def test_two_missing_copies_only_return_to_their_own_paths(
    client: TestClient, art_root: Path
) -> None:
    """Which of them a copy elsewhere is, nobody can tell."""
    copy = favorite(client, COPY)
    away = art_root.with_name("away")
    away.mkdir()
    for path in (COPY, SUNSET):
        (art_root / path).rename(away / Path(path).name)
    rescan(client)
    (art_root / "Elsewhere.jpg").write_bytes((away / "Copy.jpg").read_bytes())
    rescan(client)
    assert detail(client, "Elsewhere.jpg")["favorite"] is False
    assert missing(client) == 2

    for path in (COPY, SUNSET):
        (away / Path(path).name).rename(art_root / path)
    rescan(client)

    assert detail(client, COPY) == copy
    assert detail(client, SUNSET)["favorite"] is False
    assert missing(client) == 0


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
        assert missing(client) == 1
        assert sorted(paths(client)) == [COPY, SUNSET]

    art_root.rmdir()
    away.rename(art_root)
    lent_out.rename(art_root / BLUE_RAY)
    rescan(client)

    assert (detail(client, BLUE_RAY), detail(client, SUNSET)) == (blue, sunset)
    assert missing(client) == 0
