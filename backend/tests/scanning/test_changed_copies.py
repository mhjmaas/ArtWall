"""Files with copies that get other content, and what their artwork keeps."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to, hang_favorite, missing
from support.edit_requests import SUNSET, detail, save
from support.files import make_image

DAWN = "Albums/Dawn.jpg"
ZOO = "Zoo/Evening.jpg"
MINE = "Mine/Evening.jpg"


@pytest.fixture
def sunset(client: TestClient, art_root: Path) -> dict[str, Any]:
    """A Favorite that the user checked, in three folders of which Albums is the
    first."""
    return hang_favorite(client, art_root, ZOO, MINE)


def details_of(work: dict[str, Any]) -> dict[str, Any]:
    """Return what is stored about a work, without the facts about its file."""
    names = (
        "title",
        "artist",
        "year",
        "tags",
        "favorite",
        "curation_status",
        "origins",
    )
    return {name: work[name] for name in names}


@pytest.mark.parametrize("changed", [SUNSET, ZOO])
def test_a_changed_copy_becomes_a_work_of_its_own(
    client: TestClient, art_root: Path, sunset: dict[str, Any], changed: str
) -> None:
    """It starts with the same details, and goes its own way from there."""
    make_image(art_root / changed, (1, 2, 3))

    assert rescan(client)["total"] == 4

    kept = client.get(f"/api/art/{sunset['id']}").json()
    other = detail(client, changed)
    assert other["id"] != sunset["id"]
    assert details_of(kept) == details_of(other) == details_of(sunset)
    assert kept["relative_path"] == (MINE if changed == SUNSET else SUNSET)
    assert missing(client) == (0, 0)
    # A link still opens the first one.
    place = client.get("/api/art/position", params={"id": sunset["id"]}).json()
    assert place["id"] == sunset["id"]

    save(client, {"title": "The other"}, changed)
    rescan(client)
    assert client.get(f"/api/art/{sunset['id']}").json()["title"] == "Mine"
    assert detail(client, changed)["title"] == "The other"


def test_copies_that_all_change_alike_stay_one_work(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    make_image(art_root / SUNSET, (1, 2, 3))
    copy_to(art_root, SUNSET, ZOO, MINE)

    assert rescan(client)["total"] == 3

    place = client.get("/api/art/position", params={"id": sunset["id"]}).json()
    found = client.get(f"/api/art/{place['id']}").json()
    assert found["id"] != sunset["id"]
    assert details_of(found) == details_of(sunset)
    assert missing(client) == (0, 0)


def test_of_copies_that_change_apart_the_first_one_goes_on(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """And the others start with its details."""
    for index, path in enumerate((SUNSET, ZOO, MINE)):
        make_image(art_root / path, (index * 90, 20, 30))

    assert rescan(client)["total"] == 5

    works = [detail(client, path) for path in (SUNSET, ZOO, MINE)]
    assert len({one["id"] for one in works}) == 3
    assert [details_of(one) for one in works] == [details_of(sunset)] * 3
    place = client.get("/api/art/position", params={"id": sunset["id"]}).json()
    assert place["id"] == works[0]["id"]


def test_a_file_that_gets_the_content_of_another_work_becomes_its_place(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """The one that it was becomes a missing work, and returns with what it had."""
    dawn = save(client, {"title": "Before sunrise"}, DAWN)
    content = (art_root / DAWN).read_bytes()

    copy_to(art_root, SUNSET, DAWN)
    assert rescan(client)["total"] == 2

    found = client.get(f"/api/art/{sunset['id']}").json()
    assert (found["relative_path"], found["title"]) == (DAWN, "Mine")
    assert missing(client) == (1, 0)

    (art_root / DAWN).write_bytes(content)
    rescan(client)
    assert details_of(detail(client, DAWN)) == details_of(dawn)
    assert missing(client) == (0, 0)


def test_a_copy_that_gets_the_content_of_another_work_only_becomes_its_place(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """It is not missing from its own work, which has other files."""
    dawn = detail(client, DAWN)

    copy_to(art_root, DAWN, ZOO)
    rescan(client)

    assert client.get(f"/api/art/{sunset['id']}").json()["title"] == "Mine"
    assert client.get(f"/api/art/{dawn['id']}").json()["title"] == dawn["title"]
    assert missing(client) == (0, 0)


def test_a_missing_copy_returns_to_what_it_was_when_the_others_changed(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """As a work of its own, because its content is not that of the others now. It
    starts with the details that these have."""
    away = art_root.with_name("away.jpg")
    (art_root / ZOO).rename(away)
    rescan(client)
    make_image(art_root / SUNSET, (1, 2, 3))
    copy_to(art_root, SUNSET, MINE)
    rescan(client)
    save(client, {"title": "Later"})
    assert missing(client) == (0, 1)

    away.rename(art_root / ZOO)
    rescan(client)

    assert missing(client) == (0, 0)
    assert detail(client, ZOO)["title"] == "Later"
    assert detail(client, ZOO)["id"] != detail(client)["id"]


def test_an_edited_copy_keeps_its_details_when_another_moves_in_the_same_scan(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """A path that still has a file is not gone, so the other one is what moved."""
    make_image(art_root / SUNSET, (1, 2, 3))
    (art_root / ZOO).rename(art_root / "Mine" / "Moved.jpg")

    assert rescan(client)["total"] == 4

    kept = client.get(f"/api/art/{sunset['id']}").json()
    assert details_of(detail(client)) == details_of(kept) == details_of(sunset)
    assert [one["relative_path"] for one in kept["places"]] == [
        MINE,
        "Mine/Moved.jpg",
    ]
    assert missing(client) == (0, 0)


def test_an_edited_copy_keeps_its_details_when_another_is_added(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """The copies that stayed tell where the new one is from."""
    copy_to(art_root, ZOO, "Mine/Added.jpg")
    make_image(art_root / SUNSET, (1, 2, 3))

    rescan(client)

    assert details_of(detail(client)) == details_of(sunset)
    assert missing(client) == (0, 0)


def test_a_file_that_moved_leaves_its_name_to_a_new_picture(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """Of a work with one file, which has to be the one that moved."""
    dawn = save(client, {"title": "Before sunrise"}, DAWN)
    (art_root / DAWN).rename(art_root / "Albums" / "Early.jpg")
    make_image(art_root / DAWN, (1, 2, 3))

    rescan(client)

    assert detail(client, "Albums/Early.jpg")["id"] == dawn["id"]
    assert detail(client, DAWN)["title"] == "Dawn"


def test_a_new_picture_in_a_folder_that_was_replaced_is_new(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """The other works tell that the old folder has another name now, so its copy moved
    along, and the file with its old name is another picture."""
    make_image(art_root / "Zoo" / "Lion.png", (200, 10, 10))
    rescan(client)
    (art_root / "Zoo").rename(art_root / "Animals")
    make_image(art_root / ZOO, (1, 2, 3))

    rescan(client)

    kept = client.get(f"/api/art/{sunset['id']}").json()
    assert "Animals/Evening.jpg" in [one["relative_path"] for one in kept["places"]]
    assert (detail(client, ZOO)["title"], missing(client)) == ("Evening", (0, 0))


def test_an_edited_copy_keeps_its_details_when_only_its_neighbor_moved(
    client: TestClient, art_root: Path, sunset: dict[str, Any]
) -> None:
    """Its folder is still there with another file, so it was not renamed."""
    make_image(art_root / "Zoo" / "Lion.png", (200, 10, 10))
    make_image(art_root / "Zoo" / "Ape.png", (10, 200, 10))
    rescan(client)
    copy_to(art_root, ZOO, "Animals/Evening.jpg")
    (art_root / "Zoo" / "Lion.png").rename(art_root / "Animals" / "Lion.png")
    make_image(art_root / ZOO, (1, 2, 3))

    rescan(client)

    assert details_of(detail(client, ZOO)) == details_of(sunset)
