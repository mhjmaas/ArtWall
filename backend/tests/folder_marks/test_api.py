"""Marking what each folder holds, through the API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.edit_requests import SUNSET, detail, save
from support.files import file_snapshot, make_image

BLUE_RAY = "Albums/Nested/Blue-Ray.png"


def _folders(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/folders")
    assert response.status_code == 200, response.text
    folders: dict[str, Any] = response.json()
    return folders


def test_lists_the_art_root_and_its_folders_with_their_pictures(
    client: TestClient, art_root: Path
) -> None:
    """Every folder counts the pictures in it and in its subfolders."""
    folders = _folders(client)

    assert folders["root"] == str(art_root)
    assert [(f["path"], f["count"]) for f in folders["folders"]] == [
        ("", 3),
        ("Albums", 3),
        ("Albums/Nested", 1),
    ]


def _mark(client: TestClient, folder: str, kind: str | None) -> dict[str, Any]:
    response = client.put("/api/folders/mark", json={"folder": folder, "kind": kind})
    assert response.status_code == 200, response.text
    folders: dict[str, Any] = response.json()
    assert folders == _folders(client)
    return folders


def _kinds(folders: dict[str, Any]) -> dict[str, tuple[str | None, str]]:
    return {f["path"]: (f["mark"], f["kind"]) for f in folders["folders"]}


def _kind_of(client: TestClient, relative_path: str) -> str:
    return str(detail(client, relative_path)["kind"])


def test_the_art_root_is_other_until_it_is_marked(client: TestClient) -> None:
    folders = _folders(client)

    assert _kinds(folders) == {
        "": (None, "other"),
        "Albums": (None, "other"),
        "Albums/Nested": (None, "other"),
    }
    assert folders["summary"] == {"art": 0, "ai-image": 0, "other": 3}
    assert _kind_of(client, SUNSET) == "other"


def test_marking_the_art_root_marks_the_whole_library(client: TestClient) -> None:
    folders = _mark(client, "", "art")

    assert _kinds(folders) == {
        "": ("art", "art"),
        "Albums": (None, "art"),
        "Albums/Nested": (None, "art"),
    }
    assert folders["summary"] == {"art": 3, "ai-image": 0, "other": 0}
    assert _kind_of(client, SUNSET) == "art"
    assert _kind_of(client, BLUE_RAY) == "art"


def test_one_subfolder_as_art_leaves_everything_else_out(client: TestClient) -> None:
    folders = _mark(client, "Albums/Nested", "art")

    assert _kinds(folders)["Albums"] == (None, "other")
    assert _kinds(folders)["Albums/Nested"] == ("art", "art")
    assert folders["summary"] == {"art": 1, "ai-image": 0, "other": 2}
    assert _kind_of(client, BLUE_RAY) == "art"
    assert _kind_of(client, SUNSET) == "other"


def test_an_exception_inside_a_marked_folder(client: TestClient) -> None:
    _mark(client, "Albums", "art")
    folders = _mark(client, "Albums/Nested", "ai-image")

    assert folders["summary"] == {"art": 2, "ai-image": 1, "other": 0}
    assert _kind_of(client, BLUE_RAY) == "ai-image"


def test_removing_a_mark_follows_the_folder_around_it_again(
    client: TestClient,
) -> None:
    _mark(client, "", "art")
    _mark(client, "Albums/Nested", "other")
    folders = _mark(client, "Albums/Nested", None)

    assert _kinds(folders)["Albums/Nested"] == (None, "art")
    assert _kind_of(client, BLUE_RAY) == "art"


def test_a_mark_changes_only_the_kind(client: TestClient) -> None:
    """Also when a folder is no longer art, its works keep their details."""
    save(client, {"title": "Evening", "tags": ["dusk"]})
    _mark(client, "", "art")
    _mark(client, "", "other")

    artwork = detail(client)
    assert (artwork["title"], artwork["tags"]) == ("Evening", ["dusk"])
    assert artwork["curation_status"] == "checked-by-you"
    assert artwork["kind"] == "other"


def test_new_artwork_gets_the_kind_of_its_folder(
    client: TestClient, art_root: Path
) -> None:
    _mark(client, "Albums", "art")
    make_image(art_root / "Albums" / "Nested" / "New.png", (9, 90, 9))
    make_image(art_root / "Loose.png", (90, 9, 9))
    rescan(client)

    assert _kind_of(client, "Albums/Nested/New.png") == "art"
    assert _kind_of(client, "Loose.png") == "other"
    assert _folders(client)["summary"] == {"art": 4, "ai-image": 0, "other": 1}


def test_an_artwork_that_moves_takes_the_kind_of_its_new_folder(
    client: TestClient, art_root: Path
) -> None:
    _mark(client, "Albums/Nested", "ai-image")
    _mark(client, "Albums", "art")
    (art_root / "Albums" / "Sunset_One.jpg").rename(
        art_root / "Albums" / "Nested" / "Sunset_One.jpg"
    )
    rescan(client)

    assert _kind_of(client, "Albums/Nested/Sunset_One.jpg") == "ai-image"


def test_a_kind_set_on_one_artwork_wins_over_its_folder(client: TestClient) -> None:
    save(client, {"kind": "ai-image"})
    folders = _mark(client, "Albums", "art")

    assert _kind_of(client, SUNSET) == "ai-image"
    assert detail(client)["folder_kind"] == "art"
    assert [(f["path"], f["own"]) for f in folders["folders"]] == [
        ("", 1),
        ("Albums", 1),
        ("Albums/Nested", 0),
    ]
    assert folders["summary"] == {"art": 2, "ai-image": 1, "other": 0}


def test_choosing_the_kind_of_its_folder_makes_it_its_own(
    client: TestClient,
) -> None:
    """Chosen while the folder gives the same kind, it stays when the mark changes."""
    _mark(client, "", "art")
    assert save(client, {"kind": "art"})["origins"]["kind"] == {"type": "user"}
    _mark(client, "", "other")

    assert _kind_of(client, SUNSET) == "art"


def test_as_its_folder_undoes_a_kind_of_its_own(client: TestClient) -> None:
    save(client, {"kind": "ai-image"})
    _mark(client, "Albums", "art")
    saved = save(client, {"kind": None})

    assert (saved["kind"], saved["origins"]["kind"]) == ("art", None)
    _mark(client, "Albums", "other")
    assert _kind_of(client, SUNSET) == "other"


def test_a_kind_of_its_own_goes_along_when_the_artwork_moves(
    client: TestClient, art_root: Path
) -> None:
    _mark(client, "Albums", "art")
    save(client, {"kind": "other"})
    (art_root / "Albums" / "Sunset_One.jpg").rename(art_root / "Sunset_One.jpg")
    rescan(client)

    assert _kind_of(client, "Sunset_One.jpg") == "other"
    assert detail(client, "Sunset_One.jpg")["origins"]["kind"] == {"type": "user"}


def test_the_marks_of_a_missing_folder_wait_for_it(
    client: TestClient, art_root: Path, tmp_path: Path
) -> None:
    _mark(client, "Albums/Nested", "ai-image")
    nested = art_root / "Albums" / "Nested"
    nested.rename(tmp_path / "away")
    rescan(client)
    assert "Albums/Nested" not in _kinds(_folders(client))

    (tmp_path / "away").rename(nested)
    rescan(client)

    assert _kinds(_folders(client))["Albums/Nested"] == ("ai-image", "ai-image")
    assert _kind_of(client, BLUE_RAY) == "ai-image"


def test_the_marks_of_a_renamed_folder_go_along(
    client: TestClient, art_root: Path
) -> None:
    """With the marks of the folders inside it."""
    _mark(client, "Albums", "art")
    _mark(client, "Albums/Nested", "ai-image")
    (art_root / "Albums").rename(art_root / "Pictures")
    rescan(client)

    assert _kinds(_folders(client)) == {
        "": (None, "other"),
        "Pictures": ("art", "art"),
        "Pictures/Nested": ("ai-image", "ai-image"),
    }
    assert _kind_of(client, "Pictures/Sunset_One.jpg") == "art"


def test_the_marks_of_a_moved_folder_go_along(
    client: TestClient, art_root: Path
) -> None:
    _mark(client, "Albums/Nested", "ai-image")
    (art_root / "Prints").mkdir()
    (art_root / "Albums" / "Nested").rename(art_root / "Prints" / "Generated")
    rescan(client)

    kinds = _kinds(_folders(client))
    assert kinds["Prints/Generated"] == ("ai-image", "ai-image")
    assert _kind_of(client, "Prints/Generated/Blue-Ray.png") == "ai-image"


def test_a_mark_that_the_other_folder_has_stays(
    client: TestClient, art_root: Path
) -> None:
    make_image(art_root / "Prints" / "Etching.png", (60, 60, 60))
    rescan(client)
    _mark(client, "Albums/Nested", "ai-image")
    _mark(client, "Prints", "art")
    (art_root / "Albums" / "Nested" / "Blue-Ray.png").rename(
        art_root / "Prints" / "Blue-Ray.png"
    )
    rescan(client)

    assert _kinds(_folders(client))["Prints"] == ("art", "art")
    assert _kind_of(client, "Prints/Etching.png") == "art"


def test_a_folder_whose_works_went_to_several_folders_is_missing(
    client: TestClient, art_root: Path
) -> None:
    make_image(art_root / "Albums" / "Nested" / "Second.png", (70, 20, 20))
    rescan(client)
    _mark(client, "Albums/Nested", "ai-image")
    nested = art_root / "Albums" / "Nested"
    for name, folder in (("Blue-Ray.png", "One"), ("Second.png", "Two")):
        (art_root / folder).mkdir()
        (nested / name).rename(art_root / folder / name)
    rescan(client)
    assert _kinds(_folders(client))["One"] == (None, "other")

    make_image(nested / "Back.png", (5, 50, 5))
    rescan(client)
    assert _kind_of(client, "Albums/Nested/Back.png") == "ai-image"


def test_marks_leave_the_art_root_and_the_wall_as_they_are(
    client: TestClient, art_root: Path
) -> None:
    """Other pictures and AI images still hang on the wall."""
    before = file_snapshot(art_root)
    _mark(client, "", "ai-image")
    _mark(client, "Albums", "other")

    assert file_snapshot(art_root) == before
    assert client.get("/api/art").json()["total"] == 3


def test_a_mark_is_for_a_folder_with_art_and_one_of_three_kinds(
    client: TestClient,
) -> None:
    for folder in ("Nowhere", "albums", "Albums/Sunset_One.jpg", "Albums/"):
        response = client.put(
            "/api/folders/mark", json={"folder": folder, "kind": "art"}
        )
        assert response.status_code == 404, folder
        assert response.json()["detail"] == {
            "code": "folder-not-there",
            "values": {"folder": folder},
        }
    response = client.put("/api/folders/mark", json={"folder": "", "kind": "poster"})
    assert response.status_code == 422
    [refused] = response.json()["detail"]
    assert (refused["loc"], refused["code"]) == (["body", "kind"], "not-accepted")
    assert _folders(client)["summary"]["other"] == 3


@pytest.mark.parametrize("body", ["", "{broken"], ids=["empty", "broken"])
def test_a_request_that_cannot_be_read_is_told_as_any_other(
    client: TestClient, body: str
) -> None:
    response = client.put(
        "/api/folders/mark",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    [refused] = response.json()["detail"]
    assert (refused["loc"][0], refused["code"], refused["values"]) == (
        "body",
        "not-accepted",
        {},
    )


def test_works_that_move_into_the_art_root_leave_it_other(
    client: TestClient, art_root: Path
) -> None:
    """The art root is no folder that a mark moves to, so the marks wait."""
    _mark(client, "Albums/Nested", "art")
    (art_root / "Albums" / "Nested" / "Blue-Ray.png").rename(art_root / "Blue-Ray.png")
    rescan(client)

    assert _kinds(_folders(client))[""] == (None, "other")
    assert _kind_of(client, "Blue-Ray.png") == "other"
