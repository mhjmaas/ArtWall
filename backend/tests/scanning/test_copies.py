"""Identical files in the art root, which are one artwork, as they come and go."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to, hang_favorite, missing
from support.edit_requests import SUNSET, detail

DAWN = "Albums/Dawn.jpg"
ZOO = "Zoo/Evening.jpg"


def paths(client: TestClient) -> list[str]:
    """Return where every artwork hangs."""
    items = client.get("/api/art", params={"limit": 100}).json()["items"]
    return [one["relative_path"] for one in items]


@pytest.fixture
def sunset(client: TestClient, art_root: Path) -> dict[str, Any]:
    """A Favorite with a title of the user, which is in two folders."""
    return hang_favorite(client, art_root, ZOO)


def test_identical_files_hang_once_in_the_first_folder(
    client: TestClient, art_root: Path
) -> None:
    """By an ID that is their content, wherever they are."""
    copy_to(art_root, SUNSET, ZOO, "Albums/Nested/Boats.jpg", "Albums/Zebra.jpg")

    page = rescan(client)

    assert [one["relative_path"] for one in page["items"]] == [
        DAWN,
        SUNSET,
        "Albums/Nested/Blue-Ray.png",
    ]
    assert (page["total"], page["works"]) == (3, 3)
    sunset = page["items"][1]
    assert sunset["id"] == f"sha256:{sunset['sha256']}"
    assert client.get("/api/scan/status").json()["count"] == 3


@pytest.mark.parametrize("change", ["add", "rename", "move", "delete"])
@pytest.mark.parametrize("file", [SUNSET, ZOO])
def test_a_copy_that_comes_or_goes_keeps_the_artwork(
    client: TestClient,
    art_root: Path,
    sunset: dict[str, Any],
    change: str,
    file: str,
) -> None:
    """With its ID and every detail, whichever of its files it is."""
    source = art_root / file
    if change == "add":
        copy_to(art_root, file, "A first folder/Copy.jpg")
    elif change == "rename":
        source.rename(source.with_name("Another name.jpg"))
    elif change == "move":
        (art_root / "New").mkdir()
        source.rename(art_root / "New" / source.name)
    else:
        source.unlink()

    rescan(client)

    found = client.get(f"/api/art/{sunset['id']}").json()
    facts = {"relative_path", "filename", "folder", "modified_at", "places"}
    for name in sunset.keys() - facts:
        assert found[name] == sunset[name], name
    assert missing(client) == ((0, 1) if change == "delete" else (0, 0))


def test_the_last_copy_that_goes_makes_it_a_missing_work(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """Its missing copy is no copy of another work any more, until one returns."""
    (art_root / ZOO).rename(art_root.with_name("away.jpg"))
    rescan(client)
    assert missing(client) == (0, 1)
    (art_root / SUNSET).unlink()
    rescan(client)
    assert missing(client) == (1, 0)

    art_root.with_name("away.jpg").rename(art_root / ZOO)
    rescan(client)

    assert missing(client) == (0, 1)
    assert detail(client, ZOO)["title"] == "Mine"


def test_a_missing_copy_stays_missing_when_others_are_added(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """Until it returns, or the user removes it."""
    away = art_root.with_name("away.jpg")
    (art_root / ZOO).rename(away)
    rescan(client)
    copy_to(art_root, SUNSET, "Zoo/Another.jpg")
    rescan(client)
    assert missing(client) == (0, 1)

    away.rename(art_root / ZOO)
    rescan(client)

    assert missing(client) == (0, 0)


@pytest.mark.parametrize(
    ("works", "copies", "removed"),
    [(1, 1, True), (0, 1, False), (1, 0, False), (2, 1, False), (1, 2, False)],
)
def test_removing_needs_both_numbers(
    client: TestClient,
    art_root: Path,
    sunset: dict[str, Any],
    works: int,
    copies: int,
    removed: bool,
) -> None:
    """A drive may go while the question is open, so then nothing is forgotten."""
    (art_root / ZOO).unlink()
    (art_root / DAWN).unlink()
    rescan(client)

    told = {"works": works, "copies": copies}
    answer = client.delete("/api/scan/missing", params=told)

    if removed:
        assert answer.status_code == 204
        assert missing(client) == (0, 0)
    else:
        assert (answer.status_code, answer.json()["detail"]) == (
            409,
            {"code": "other-works-missing", "values": {"works": 1, "copies": 1}},
        )
        assert missing(client) == (1, 1)
    assert detail(client)["title"] == "Mine"
