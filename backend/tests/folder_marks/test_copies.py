"""The kind of artwork that is in folders with different marks, or lacks a file."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.copies import copy_to, missing, missing_from
from support.curator_runs import mark_folders
from support.edit_requests import SUNSET, detail
from support.files import make_image


def sunset(client: TestClient) -> dict[str, Any]:
    """Return everything about the picture that has copies."""
    items = client.get("/api/art", params={"limit": 100}).json()["items"]
    found = next(one for one in items if one["title"] == "Sunset One")
    details: dict[str, Any] = client.get(f"/api/art/{found['id']}").json()
    return details


@pytest.mark.parametrize(
    ("marks", "kind"),
    [
        ({"Albums": "art", "Zoo": "ai-image", "Mine": "other"}, "ai-image"),
        ({"Albums": "ai-image", "Zoo": "art", "Mine": "art"}, "ai-image"),
        ({"Albums": "art", "Zoo": "other"}, "other"),
        ({"Zoo": "art"}, "art"),
        # The mark of a folder around it counts, and the nearest one of each file.
        ({"": "art", "Zoo": "ai-image", "Zoo/Animals": "art"}, "art"),
        ({"": "other", "Albums": "art"}, "other"),
        ({}, "other"),
    ],
)
def test_the_strongest_mark_of_its_folders_gives_the_kind(
    client: TestClient, art_root: Path, marks: dict[str, str], kind: str
) -> None:
    """Folders without a mark say nothing."""
    copy_to(art_root, SUNSET, "Zoo/Animals/Lion.jpg", "Mine/Evening.jpg")
    rescan(client)

    mark_folders(client, marks)

    assert (sunset(client)["kind"], sunset(client)["folder_kind"]) == (kind, kind)
    rescan(client)
    assert sunset(client)["kind"] == kind


def test_a_kind_that_the_user_chose_wins_over_all_folders(
    client: TestClient, art_root: Path
) -> None:
    copy_to(art_root, SUNSET, "Zoo/Lion.jpg")
    rescan(client)
    mark_folders(client, {"Albums": "other", "Zoo": "ai-image"})

    client.patch(f"/api/art/{sunset(client)['id']}", json={"kind": "art"})
    rescan(client)

    assert (sunset(client)["kind"], sunset(client)["folder_kind"]) == (
        "art",
        "ai-image",
    )


def test_a_picture_does_not_become_art_while_its_ai_folder_is_away(
    client: TestClient, art_root: Path
) -> None:
    """Otherwise a drive that is not connected could send it to a model."""
    copy_to(art_root, SUNSET, "Drive/AI/Lion.jpg", "Drive/Family/Us.jpg")
    make_image(art_root / "Drive" / "AI" / "Robot.png", (1, 2, 3))
    rescan(client)
    mark_folders(
        client, {"Albums": "art", "Drive/AI": "ai-image", "Drive/Family": "other"}
    )
    away = art_root.with_name("away")

    (art_root / "Drive").rename(away)
    for _ in range(2):
        rescan(client)
        assert sunset(client)["kind"] == "ai-image"
    assert missing(client) == (1, 2)
    # Not by another mark either, nor by another copy that is added.
    mark_folders(client, {"": "art"})
    assert sunset(client)["kind"] == "ai-image"
    copy_to(art_root, SUNSET, "Albums/Again.jpg")
    rescan(client)
    assert sunset(client)["kind"] == "ai-image"

    away.rename(art_root / "Drive")
    rescan(client)
    assert (sunset(client)["kind"], missing(client)) == ("ai-image", (0, 0))

    (art_root / "Drive" / "AI" / "Lion.jpg").unlink()
    rescan(client)
    assert sunset(client)["kind"] == "ai-image"
    told = {"works": 0, "copies": 1}
    assert client.delete("/api/scan/missing", params=told).is_success
    assert sunset(client)["kind"] == "other"


def test_a_missing_work_does_not_return_as_art_from_another_folder(
    client: TestClient, art_root: Path
) -> None:
    """While its AI image is away, a copy among the art says nothing about that one."""
    make_image(art_root / "Drive" / "Lion.png", (1, 2, 3))
    make_image(art_root / "Drive" / "Robot.png", (3, 2, 1))
    rescan(client)
    mark_folders(client, {"Albums": "art", "Drive": "ai-image"})
    (art_root / "Drive").rename(art_root.with_name("away"))
    rescan(client)
    assert missing(client) == (2, 0)

    make_image(art_root / "Albums" / "Lion.png", (1, 2, 3))
    page = rescan(client)

    [lion] = [one for one in page["items"] if one["title"] == "Lion"]
    assert client.get(f"/api/art/{lion['id']}").json()["kind"] == "ai-image"
    assert missing(client) == (1, 1)


def test_a_renamed_folder_keeps_its_mark_when_its_works_have_copies(
    client: TestClient, art_root: Path
) -> None:
    """Also when every one of them hangs in another folder."""
    copy_to(art_root, SUNSET, "Zoo/Lion.jpg")
    copy_to(art_root, "Albums/Dawn.jpg", "Zoo/Birds/Lark.jpg", "Zoo/Birds/Owl.jpg")
    rescan(client)
    mark_folders(client, {"Albums": "art", "Zoo": "ai-image", "Zoo/Birds": "other"})

    (art_root / "Zoo").rename(art_root / "Animals")
    rescan(client)

    marks = {
        one["path"]: one["mark"]
        for one in client.get("/api/folders").json()["folders"]
        if one["mark"]
    }
    assert marks == {"Albums": "art", "Animals": "ai-image", "Animals/Birds": "other"}
    assert missing(client) == (0, 0)
    assert sunset(client)["kind"] == "ai-image"


def test_folders_tell_how_many_works_have_another_kind_by_another_folder(
    client: TestClient, art_root: Path
) -> None:
    """Beside those with a kind that the user chose."""
    copy_to(art_root, SUNSET, "Zoo/Lion.jpg")
    copy_to(art_root, "Albums/Dawn.jpg", "Zoo/Owl.jpg", "Albums/Nested/Owl.jpg")
    page = rescan(client)
    mark_folders(client, {"Albums": "art", "Zoo": "ai-image"})
    dawn = page["items"][0]["id"]
    client.patch(f"/api/art/{dawn}", json={"kind": "art"})

    answer = client.get("/api/folders").json()

    assert [
        (one["path"], one["count"], one["own"], one["by_other_folder"])
        for one in answer["folders"]
    ] == [
        # The folder that gives the other kind is inside it.
        ("", 3, 1, 0),
        ("Albums", 3, 1, 1),
        ("Albums/Nested", 2, 1, 0),
        ("Zoo", 2, 1, 0),
    ]
    assert answer["summary"] == {"art": 2, "ai-image": 1, "other": 0}


def test_an_ai_image_stays_one_when_its_only_copy_was_edited_meanwhile(
    client: TestClient, art_root: Path
) -> None:
    """The missing file has the content from before the edit, so its mark counts for
    that picture once it is there again."""
    copy_to(art_root, SUNSET, "Drive/AI/Lion.jpg")
    original = (art_root / SUNSET).read_bytes()
    rescan(client)
    mark_folders(client, {"Albums": "art", "Drive/AI": "ai-image"})
    (art_root / "Drive").rename(art_root.with_name("away"))
    rescan(client)
    make_image(art_root / SUNSET, (1, 2, 3))
    rescan(client)

    (art_root / "Albums" / "Original.jpg").write_bytes(original)
    rescan(client)

    back = detail(client, "Albums/Original.jpg")
    assert (back["kind"], missing(client)) == ("ai-image", (0, 1))
    assert missing_from(back) == ["Drive/AI/Lion.jpg"]
    # The edited picture is like any copy that changed, which has its own folders.
    edited = detail(client)
    assert (edited["kind"], missing_from(edited)) == ("art", [])


@pytest.mark.parametrize("meanwhile", ["edited", "another work"])
def test_an_ai_image_stays_one_when_its_only_copy_gets_its_content_back(
    client: TestClient, art_root: Path, meanwhile: str
) -> None:
    """Whether that file was another picture for a while, or a place of another work."""
    copy_to(art_root, SUNSET, "Drive/AI/Lion.jpg")
    original = (art_root / SUNSET).read_bytes()
    rescan(client)
    mark_folders(client, {"Albums": "art", "Drive/AI": "ai-image"})
    (art_root / "Drive").rename(art_root.with_name("away"))
    if meanwhile == "edited":
        make_image(art_root / SUNSET, (1, 2, 3))
    else:
        copy_to(art_root, "Albums/Dawn.jpg", SUNSET)
    rescan(client)

    (art_root / SUNSET).write_bytes(original)
    rescan(client)

    assert (detail(client)["kind"], missing(client)) == ("ai-image", (0, 1))
    assert missing_from(detail(client)) == ["Drive/AI/Lion.jpg"]


def test_a_new_copy_does_not_carry_the_mark_of_a_folder_that_is_away(
    client: TestClient, art_root: Path
) -> None:
    """It is among other pictures, about which that folder says nothing."""
    copy_to(art_root, SUNSET, "Drive/Boats.jpg")
    rescan(client)
    mark_folders(client, {"Drive": "art"})
    (art_root / "Drive").rename(art_root.with_name("away"))
    rescan(client)

    copy_to(art_root, SUNSET, "Inbox/Boats.jpg")
    make_image(art_root / "Inbox" / "Family.png", (1, 2, 3))
    rescan(client)

    folders = client.get("/api/folders").json()["folders"]
    assert [one["path"] for one in folders if one["mark"]] == []
    assert detail(client, "Inbox/Family.png")["kind"] == "other"
    assert missing(client) == (0, 1)
