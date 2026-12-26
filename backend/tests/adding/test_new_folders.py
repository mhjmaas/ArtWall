"""Adding a picture to a folder that is new or empty, which marks what it holds."""

from __future__ import annotations

import shutil
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.adding.writing import FileBeingAdded
from artwall.core.config import Settings
from support.client import ClientFactory, rescan
from support.copies import copy_to
from support.edit_requests import SUNSET, detail
from support.files import file_snapshot, make_image
from support.pictures_to_add import (
    folder_named,
    folders,
    mark,
    marks,
    picture,
    put,
    put_in_new,
    save,
    saved,
    sent,
)


def a_picture(client: TestClient) -> str:
    id: str = sent(client, picture())["id"]
    return id


def test_a_new_folder_follows_the_mark_around_it(
    client: TestClient, settings: Settings
) -> None:
    mark(client, "Albums", "art")
    id = a_picture(client)
    assert folder_named(client, "Albums", "Klee")["folder"]["kind"] == "art"
    work = put_in_new(client, id, "Albums", "Klee")
    assert work["relative_path"] == "Albums/Klee/Harbor.jpg"
    assert (settings.art_root / work["relative_path"]).is_file()
    assert (work["kind"], work["origins"]["kind"]) == ("art", None)
    assert marks(client)["Albums/Klee"] is None
    # It goes on following it.
    mark(client, "Albums", "other")
    assert detail(client, work["relative_path"])["kind"] == "other"


@pytest.mark.parametrize("is_new", [True, False])
def test_another_choice_marks_the_folder(
    client: TestClient, settings: Settings, is_new: bool
) -> None:
    mark(client, "Albums", "art")
    if is_new:
        work = put_in_new(client, a_picture(client), "Albums", "Klee", holds="ai-image")
    else:
        (settings.art_root / "Albums" / "Klee").mkdir()
        answer = put(client, a_picture(client), "Albums/Klee", holds="ai-image")
        work = answer.json()["artwork"]
    assert (work["kind"], work["folder_kind"]) == ("ai-image", "ai-image")
    assert work["origins"]["kind"] is None
    assert marks(client)["Albums/Klee"] == "ai-image"
    # What follows gets it too, also from a scan.
    assert folders(client)["Albums/Klee"]["kind"] == "ai-image"
    next_one = saved(client, a_picture(client), "Albums/Klee", None)["artwork"]
    assert next_one["kind"] == "ai-image"
    make_image(settings.art_root / "Albums" / "Klee" / "Fish.png", (8, 7, 6))
    rescan(client)
    assert detail(client, "Albums/Klee/Fish.png")["kind"] == "ai-image"


@pytest.mark.parametrize("is_new", [True, False])
def test_without_a_mark_around_it_the_question_has_to_be_answered(
    client: TestClient, settings: Settings, is_new: bool
) -> None:
    where: dict[str, Any] = {"folder": "Albums", "new_folder": "Klee"}
    if not is_new:
        (settings.art_root / "Albums" / "Klee").mkdir()
        where = {"folder": "Albums/Klee"}
    id = a_picture(client)
    answer = put(client, id, **where)
    assert answer.status_code == 422
    assert answer.json()["detail"] == {
        "kind": "holds-missing",
        "message": "Choose what this folder holds.",
    }
    # Only what Artwall made goes.
    assert (settings.art_root / "Albums" / "Klee").exists() is not is_new
    assert put(client, id, **where, holds="art").status_code == 200
    assert marks(client) == {"": None, "Albums": None} | {
        "Albums/Klee": "art",
        "Albums/Nested": None,
    }


def test_the_art_root_is_never_marked_by_adding(
    client_factory: ClientFactory, settings: Settings
) -> None:
    """Also not as long as it is empty, so that one picture does not decide for all."""
    shutil.rmtree(settings.art_root)
    settings.art_root.mkdir()
    with client_factory() as client:
        assert list(folders(client)) == [""]
        id = a_picture(client)
        assert put(client, id, "").json()["detail"]["kind"] == "kind-missing"
        work = put(client, id, "", holds="art").json()["artwork"]
        assert (work["kind"], work["folder_kind"]) == ("art", "other")
        assert marks(client) == {"": None}


def test_the_first_picture_of_all_in_a_new_folder(
    client_factory: ClientFactory, settings: Settings
) -> None:
    shutil.rmtree(settings.art_root)
    settings.art_root.mkdir()
    with client_factory() as client:
        work = put_in_new(client, a_picture(client), "", "Klee", holds="art")
        assert work["relative_path"] == "Klee/Harbor.jpg"
        assert marks(client) == {"": None, "Klee": "art"}
        assert rescan(client)["total"] == 1


def test_a_mark_from_before_is_shown_and_kept(
    client: TestClient, settings: Settings
) -> None:
    klee = settings.art_root / "Klee"
    make_image(klee / "Fish.png", (8, 7, 6))
    rescan(client)
    mark(client, "Klee", "ai-image")
    shutil.rmtree(klee)
    rescan(client)
    told = folder_named(client, "", "Klee")["folder"]
    assert (told["mark"], told["count"]) == ("ai-image", 0)
    work = put_in_new(client, a_picture(client), "", "Klee")
    assert work["kind"] == "ai-image"
    assert marks(client)["Klee"] == "ai-image"


@pytest.mark.parametrize(
    ("holds", "kind"), [("ai-image", "ai-image"), ("other", "other"), ("art", "art")]
)
def test_a_new_mark_counts_for_the_files_that_are_missing(
    client: TestClient, settings: Settings, holds: str, kind: str
) -> None:
    """AI images wins over Other, and both win over Art."""
    copy_to(settings.art_root, SUNSET, "Klee/Copy.jpg")
    make_image(settings.art_root / "Klee" / "Fish.png", (8, 7, 6))
    rescan(client)
    mark(client, "Albums", "art")
    shutil.rmtree(settings.art_root / "Klee")
    rescan(client)
    assert detail(client, SUNSET)["kind"] == "art"
    put_in_new(client, a_picture(client), "", "Klee", holds=holds)
    assert detail(client, SUNSET)["kind"] == kind
    # A work that is missing as a whole has it when it returns.
    make_image(settings.art_root / "Klee" / "Fish.png", (8, 7, 6))
    rescan(client)
    assert detail(client, "Klee/Fish.png")["kind"] == kind


@pytest.mark.parametrize("name", ["Klee", "klee", "KLEE"])
def test_a_folder_that_somebody_else_made_meanwhile_is_used(
    client: TestClient, settings: Settings, name: str
) -> None:
    """It holds artwork by then, so its mark stays."""
    make_image(settings.art_root / "Albums" / "Klee" / "Fish.png", (8, 7, 6))
    rescan(client)
    mark(client, "Albums/Klee", "other")
    work = put_in_new(client, a_picture(client), "Albums", name, holds="art")
    assert work["relative_path"] == "Albums/Klee/Harbor.jpg"
    assert (work["kind"], work["folder_kind"]) == ("art", "other")
    assert work["origins"]["kind"]["type"] == "user"
    assert marks(client)["Albums/Klee"] == "other"
    assert detail(client, "Albums/Klee/Fish.png")["kind"] == "other"
    # The same answer needs no kind of its own.
    work = put_in_new(client, a_picture(client), "Albums", name, holds="other")
    assert work["origins"]["kind"] is None


def test_a_folder_that_somebody_makes_in_the_last_moment_is_used_and_stays(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    albums = settings.art_root / "Albums"
    note = FileBeingAdded.note

    def late(self: FileBeingAdded) -> None:
        for name in ("Klee", "Vos"):
            (albums / name).mkdir(exist_ok=True)
        note(self)

    monkeypatch.setattr(FileBeingAdded, "note", late)
    work = put_in_new(client, a_picture(client), "Albums", "Klee", holds="art")
    assert work["relative_path"] == "Albums/Klee/Harbor.jpg"
    # It is theirs, so it stays when saving fails.
    (albums / "Vos").rmdir()
    assert put(client, a_picture(client), new_folder="Vos").status_code == 422
    assert (albums / "Vos").is_dir()


@pytest.mark.parametrize(
    "name",
    ["a/b", "/tmp", "..", ".", "", ".hidden", "thumbs", ".artwall-data", "Klee "]
    + ["a\0b", "???", "Dawn.jpg", "Klee."],
)
def test_the_server_refuses_a_name_whatever_the_page_sent(
    client: TestClient, settings: Settings, name: str
) -> None:
    before = sorted(settings.art_root.rglob("*"))
    answer = put(client, a_picture(client), new_folder=name, holds="art")
    assert answer.status_code == 422
    assert answer.json()["detail"]["kind"] == "folder-name-refused"
    assert sorted(settings.art_root.rglob("*")) == before


def test_the_folder_around_a_new_one_is_not_made_again(
    client: TestClient, settings: Settings
) -> None:
    answer = put(client, a_picture(client), "Gone", new_folder="Klee", holds="art")
    assert answer.status_code == 409
    assert answer.json()["detail"]["kind"] == "folder-gone"
    assert "“Gone” is not there now." in answer.json()["detail"]["message"]
    assert not (settings.art_root / "Gone").exists()


def test_the_very_same_file_makes_no_folder(
    client: TestClient, settings: Settings
) -> None:
    before = file_snapshot(settings.art_root)
    same = (settings.art_root / SUNSET).read_bytes()
    id = sent(client, same)["id"]
    answer = put(client, id, "", new_folder="Klee", holds="art").json()
    assert (answer["already"], answer["artwork"]["relative_path"]) == (True, SUNSET)
    assert not (settings.art_root / "Klee").exists()
    assert file_snapshot(settings.art_root) == before


def test_settings_still_refuses_to_mark_an_empty_folder(
    client: TestClient, settings: Settings
) -> None:
    (settings.art_root / "Klee").mkdir()
    wanted = {"folder": "Klee", "kind": "art"}
    assert client.put("/api/folders/mark", json=wanted).status_code == 404


def test_a_kind_for_the_picture_alone_does_not_mark_an_empty_folder(
    client: TestClient, settings: Settings
) -> None:
    """The page thought that it has artwork, which was removed meanwhile."""
    (settings.art_root / "Klee").mkdir()
    assert save(client, a_picture(client), "Klee", "art").status_code == 200
    assert marks(client)["Klee"] is None
