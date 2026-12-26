"""The folders to choose from, and the kind that a picture gets there."""

from __future__ import annotations

import shutil

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import USER
from artwall.core.config import Settings
from support.files import file_snapshot, make_image
from support.pictures_to_add import (
    folders,
    mark,
    marks,
    name_for,
    picture,
    save,
    saved,
    sent,
)


def test_every_folder_that_is_on_the_disk(
    client: TestClient, settings: Settings
) -> None:
    art_root = settings.art_root
    make_image(art_root / "Away" / "Gone.jpg", (9, 9, 9))
    make_image(art_root / "Zoo 10" / "Ten.jpg", (9, 9, 8))
    make_image(art_root / "Zoo 9" / "Nine.jpg", (9, 8, 8))
    client.post("/api/rescan")
    (art_root / "Empty").mkdir()
    (art_root / "Shelf" / "Low").mkdir(parents=True)
    make_image(art_root / "Shelf" / "High" / "Up.jpg", (9, 7, 7))
    client.post("/api/rescan")
    (art_root / "Albums" / "thumbs").mkdir()
    (art_root / "Linked").symlink_to(art_root / "Albums")
    shutil.rmtree(art_root / "Away")
    mark(client, "Albums", "art")
    found = folders(client)
    assert list(found) == (
        ["", "Albums", "Albums/Nested", "Empty"]
        + ["Shelf", "Shelf/High", "Shelf/Low", "Zoo 9", "Zoo 10"]
    )
    assert found[""] == {"path": "", "count": None, "mark": None, "kind": None}
    assert found["Albums"] == {
        "path": "Albums",
        "count": 3,
        "mark": "art",
        "kind": "art",
    }
    assert found["Albums/Nested"]["mark"] is None
    assert found["Albums/Nested"]["kind"] == "art"
    assert found["Zoo 9"]["kind"] is None
    # One with artwork in its folders alone is not empty.
    counts = {path: one["count"] for path, one in found.items()}
    assert (counts["Empty"], counts["Shelf"], counts["Shelf/Low"]) == (0, 1, 0)


def test_the_kind_follows_a_marked_folder(client: TestClient) -> None:
    mark(client, "Albums", "ai-image")
    work = saved(client, sent(client, picture())["id"], "Albums/Nested", None)
    assert work["artwork"]["kind"] == "ai-image"
    assert work["artwork"]["origins"]["kind"] is None
    # It goes on following it.
    mark(client, "Albums", "other")
    address = f"/api/art/{work['artwork']['id']}"
    assert client.get(address).json()["kind"] == "other"


def test_a_kind_that_the_user_chose_wins_and_marks_nothing(client: TestClient) -> None:
    mark(client, "Albums", "art")
    before = marks(client)
    work = saved(client, sent(client, picture())["id"], "Albums", "other")["artwork"]
    assert (work["kind"], work["folder_kind"]) == ("other", "art")
    assert work["origins"]["kind"] == USER.as_dict()
    assert marks(client) == before


def test_a_kind_is_needed_where_nobody_marked_the_folder(
    client: TestClient, settings: Settings
) -> None:
    before = file_snapshot(settings.art_root)
    id = sent(client, picture())["id"]
    answer = save(client, id, "Albums", None)
    assert answer.status_code == 422
    assert answer.json()["detail"] == {
        "kind": "kind-missing",
        "message": "Choose what this picture is. Nobody marked its folder yet.",
    }
    assert file_snapshot(settings.art_root) == before
    assert saved(client, id, "Albums", "art")["artwork"]["kind"] == "art"
    assert marks(client)["Albums"] is None


@pytest.mark.parametrize(
    "folder",
    ["..", "Albums/../..", "/tmp", "Albums//Nested", "Linked", "Linked/Nested"]
    + [".private", "thumbs", "Albums/Thumbnails", ".artwall-data", "Albums/\0", "."],
)
def test_a_folder_that_scans_would_not_find_art_in_is_refused(
    client: TestClient, settings: Settings, folder: str
) -> None:
    (settings.art_root / "Linked").symlink_to(settings.art_root / "Albums")
    before = file_snapshot(settings.art_root.parent / "art")
    answer = save(client, sent(client, picture())["id"], folder)
    assert answer.status_code == 422
    assert answer.json()["detail"]["kind"] == "folder-refused"
    assert file_snapshot(settings.art_root.parent / "art") == before


def test_a_folder_that_is_gone_is_not_made_again(
    client: TestClient, settings: Settings
) -> None:
    id = sent(client, picture())["id"]
    answer = save(client, id, "By Museum/Mauritshuis")
    assert answer.status_code == 409
    assert answer.json()["detail"] == {
        "kind": "folder-gone",
        "message": "“Mauritshuis” is not there now. Its drive may not be connected."
        " Choose another folder, or try again.",
    }
    assert not (settings.art_root / "By Museum").exists()


def test_the_art_root_itself(client: TestClient, settings: Settings) -> None:
    id = sent(client, picture())["id"]
    assert name_for(client, id, "")["name"] == "Harbor.jpg"
    assert saved(client, id, "")["artwork"]["relative_path"] == "Harbor.jpg"
    assert (settings.art_root / "Harbor.jpg").is_file()
