"""The kind of a picture that moves to a folder with another mark.

A picture that leaves an AI images or Other folder does not become art by itself. The
scan cannot tell whether it was moved, or whether its drive was disconnected while a
copy was added elsewhere.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to, missing, missing_from
from support.curator_runs import mark_folders
from support.edit_requests import detail, save
from support.files import make_image

LION = "Zoo/Lion.png"
MOVED = "Prints/Lion.png"


@pytest.fixture(autouse=True)
def pictures(client: TestClient, art_root: Path) -> None:
    """Hang a lion in a folder of its own, and art in another one."""
    make_image(art_root / LION, (1, 2, 3))
    make_image(art_root / "Prints" / "Etching.png", (60, 60, 60))
    rescan(client)


def _move(client: TestClient, art_root: Path, old: str, new: str) -> None:
    (art_root / new).parent.mkdir(parents=True, exist_ok=True)
    (art_root / old).rename(art_root / new)
    rescan(client)


def _marks(client: TestClient) -> dict[str, str]:
    folders = client.get("/api/folders").json()["folders"]
    return {one["path"]: one["mark"] for one in folders if one["mark"]}


@pytest.mark.parametrize("kind", ["ai-image", "other"])
@pytest.mark.parametrize("last", [True, False])
def test_a_picture_does_not_become_art_by_moving(
    client: TestClient, art_root: Path, kind: str, last: bool
) -> None:
    """Whether or not it was the last one in its folder, and also after more scans."""
    if not last:
        make_image(art_root / "Zoo" / "Tiger.png", (3, 2, 1))
        rescan(client)
    mark_folders(client, {"Zoo": kind, "Prints": "art"})

    _move(client, art_root, LION, MOVED)

    for _ in range(2):
        assert detail(client, MOVED)["kind"] == kind
        assert missing_from(detail(client, MOVED)) == [LION]
        assert missing(client) == (0, 1)
        rescan(client)
    assert _marks(client)["Prints"] == "art"
    assert detail(client, "Prints/Etching.png")["kind"] == "art"
    _move(client, art_root, MOVED, "Prints/Animals/Lion.png")
    assert detail(client, "Prints/Animals/Lion.png")["kind"] == kind


def test_it_becomes_art_when_the_user_says_so(
    client: TestClient, art_root: Path
) -> None:
    mark_folders(client, {"Zoo": "ai-image", "Prints": "art"})
    _move(client, art_root, LION, MOVED)

    assert save(client, {"kind": "art"}, MOVED)["kind"] == "art"
    assert save(client, {"kind": None}, MOVED)["kind"] == "ai-image"

    told = {"works": 0, "copies": 1}
    assert client.delete("/api/scan/missing", params=told).is_success
    assert detail(client, MOVED)["kind"] == "art"


def test_it_does_not_become_art_by_way_of_a_folder_without_a_mark(
    client: TestClient, art_root: Path
) -> None:
    make_image(art_root / "Zoo" / "Tiger.png", (3, 2, 1))
    rescan(client)
    mark_folders(client, {"Zoo": "ai-image", "Prints": "art"})

    _move(client, art_root, LION, "Inbox/Lion.png")
    assert detail(client, "Inbox/Lion.png")["kind"] == "ai-image"
    _move(client, art_root, "Inbox/Lion.png", MOVED)
    assert detail(client, MOVED)["kind"] == "ai-image"


def test_a_folder_that_moves_into_one_with_marks_keeps_the_kind_of_its_pictures(
    client: TestClient, art_root: Path
) -> None:
    """Each picture by its own old folder, also when a folder inside it was art."""
    make_image(art_root / "Zoo" / "Birds" / "Owl.png", (3, 2, 1))
    make_image(art_root / "Zoo" / "Cats" / "Tiger.png", (4, 5, 6))
    make_image(art_root / "Prints" / "Cats" / "Etching.png", (6, 5, 4))
    rescan(client)
    mark_folders(
        client,
        {
            "": "other",
            "Zoo": "ai-image",
            "Zoo/Birds": "art",
            "Prints": "other",
            "Prints/Cats": "art",
        },
    )

    for name in ("Lion.png", "Birds", "Cats/Tiger.png"):
        (art_root / "Zoo" / name).rename(art_root / "Prints" / name)
    rescan(client)

    kinds = {
        path: detail(client, f"Prints/{path}")["kind"]
        for path in ("Lion.png", "Birds/Owl.png", "Cats/Tiger.png", "Cats/Etching.png")
    }
    assert kinds == {
        "Lion.png": "ai-image",
        "Birds/Owl.png": "art",
        "Cats/Tiger.png": "ai-image",
        "Cats/Etching.png": "art",
    }


def test_a_file_that_moves_out_of_art_or_with_its_folder_leaves_nothing_behind(
    client: TestClient, art_root: Path
) -> None:
    """Also when the folder around the old place says more than the mark that went
    along."""
    make_image(art_root / "Prints" / "Second.png", (6, 5, 4))
    rescan(client)
    mark_folders(client, {"": "other", "Zoo": "ai-image", "Prints": "art"})

    (art_root / "Prints").rename(art_root / "Etchings")
    (art_root / "Zoo").rename(art_root / "Animals")
    rescan(client)
    assert _marks(client) == {"": "other", "Animals": "ai-image", "Etchings": "art"}
    assert detail(client, "Etchings/Etching.png")["kind"] == "art"
    assert missing(client) == (0, 0)

    _move(client, art_root, "Etchings/Etching.png", "Animals/Etching.png")
    assert detail(client, "Animals/Etching.png")["kind"] == "ai-image"
    assert missing(client) == (0, 0)


def test_a_moved_copy_keeps_the_kind_when_another_copy_stays(
    client: TestClient, art_root: Path
) -> None:
    copy_to(art_root, LION, "Prints/Copy.png")
    rescan(client)
    mark_folders(client, {"Zoo": "ai-image", "Prints": "art"})

    _move(client, art_root, LION, MOVED)

    work = detail(client, "Prints/Copy.png")
    assert (work["kind"], missing_from(work)) == ("ai-image", [LION])


def test_a_picture_that_leaves_its_name_to_another_keeps_its_kind(
    client: TestClient, art_root: Path
) -> None:
    mark_folders(client, {"Zoo": "ai-image", "Prints": "art"})

    (art_root / LION).rename(art_root / MOVED)
    make_image(art_root / LION, (9, 9, 9))
    rescan(client)

    assert detail(client, MOVED)["kind"] == "ai-image"
    assert detail(client, LION)["kind"] == "ai-image"


@pytest.mark.parametrize("away_first", [False, True])
def test_art_that_moves_to_a_folder_without_a_mark_is_no_art_any_more(
    client: TestClient, art_root: Path, away_first: bool
) -> None:
    """Whether or not a scan missed it on the way. Only a kind that keeps a picture
    from the model stays."""
    mark_folders(client, {"Prints": "art"})
    old = art_root / "Prints" / "Etching.png"
    if away_first:
        old = old.rename(art_root.with_name("Etching.png"))
        rescan(client)
    (art_root / "Inbox").mkdir()
    make_image(art_root / "Inbox" / "Family.png", (8, 8, 8))

    old.rename(art_root / "Inbox" / "Sketch.png")
    rescan(client)

    assert detail(client, "Inbox/Family.png")["kind"] == "other"
    assert detail(client, "Inbox/Sketch.png")["kind"] == "other"
    assert missing(client) == (0, 0)
