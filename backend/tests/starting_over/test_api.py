"""Starting over through the API: what goes, what stays, and what it does when it
cannot."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog.emptying import COPY_NAME
from artwall.core.config import Settings
from artwall.core.settings_file import SettingsFile
from artwall.curator.log import CuratorLog, LoggedTask
from artwall.lookup.web.settings import WebSettingsStore
from support.client import (
    ClientFactory,
    rescan,
    wait_for_art,
    wait_for_initial_scan,
)
from support.curator_runs import mark_folders, stored
from support.fake_frame import FakeFrame, running
from support.files import cache_files, file_snapshot
from support.frame_requests import connect, household
from support.language_requests import language, speak
from support.list_requests import add, lists, names
from support.pictures_to_add import is_there, picture, saved, sent, waiting_files

SETTINGS_FILES = {"contact.json", "curator_model.json", "frames.json", "sources.json"}


def start_over(
    client: TestClient, *, settings_too: bool = False, total: int = 3
) -> None:
    """Start over, and wait until the art hangs again."""
    response = client.post("/api/start-over", json={"settings_too": settings_too})
    assert response.status_code == 204, response.text
    wait_for_art(client, lambda page: page["total"] == total)


def favorites(client: TestClient) -> list[str]:
    page = client.get("/api/art", params={"favorite": True}).json()
    return [item["title"] for item in page["items"]]


def change_everything(client: TestClient) -> None:
    """Do a bit of all that a user can do with the catalog."""
    work = client.get("/api/art").json()["items"][0]["id"]
    assert client.put(f"/api/art/{work}/favorite", json={"favorite": True}).is_success
    mark_folders(client, {"Albums": "art"})
    add(client, "tags", "Only mine")
    saved = client.post("/api/saved-searches", json={"name": "Mine", "text": "sunset"})
    assert saved.is_success, saved.text
    client.put("/api/first-setup/step", json={"step": "ready"})
    client.post("/api/first-setup/finish")


@pytest.fixture
def living_room() -> Iterator[FakeFrame]:
    with running(FakeFrame()) as frame:
        yield frame


def test_everything_in_the_catalog_goes_and_the_art_hangs_again(
    client: TestClient, settings: Settings
) -> None:
    fresh_lists = lists(client)
    before = client.get("/api/scan/status").json()["snapshot"]
    change_everything(client)
    assert len(favorites(client)) == 1

    start_over(client)

    assert favorites(client) == []
    assert client.get("/api/saved-searches").json() == {"items": []}
    assert names(lists(client), "tags") == names(fresh_lists, "tags")
    kinds = client.get("/api/art/options").json()["kinds"]
    assert {one["name"] for one in kinds if one["count"]} == {"other"}
    assert client.get("/api/first-setup").json() == {
        "finished": False,
        "step": None,
        "tried": [],
        "asks_language": True,
    }
    # Open walls load anew because of it.
    assert client.get("/api/scan/status").json()["snapshot"] > before


def test_pictures_to_add_go_too(client: TestClient, settings: Settings) -> None:
    waiting = sent(client, picture())["id"]
    added = sent(client, picture())["id"]
    saved(client, added)

    start_over(client, total=4)

    assert not is_there(client, waiting)
    # The answer about the other one is of the old catalog.
    assert waiting_files(settings) == []
    assert is_there(client, sent(client, picture())["id"])


def test_it_says_so_when_a_picture_to_add_stays(
    client: TestClient, settings: Settings
) -> None:
    sent(client, picture())
    root = settings.data_dir / "pictures-to-add"
    root.chmod(0o500)
    try:
        response = client.post("/api/start-over", json={"settings_too": False})
    finally:
        root.chmod(0o700)
    assert response.status_code == 500
    assert response.json()["detail"] == {
        "code": "not-everything-removed",
        "values": {},
    }


def test_a_copy_of_the_catalog_is_kept(client: TestClient, settings: Settings) -> None:
    change_everything(client)

    start_over(client)

    with closing(sqlite3.connect(settings.data_dir / COPY_NAME)) as copy:
        assert copy.execute("SELECT sum(favorite) FROM artworks").fetchone() == (1,)
        assert copy.execute("SELECT name FROM saved_searches").fetchall() == [("Mine",)]


def copied_searches(settings: Settings) -> list[str]:
    with closing(sqlite3.connect(settings.data_dir / COPY_NAME)) as copy:
        return [name for (name,) in copy.execute("SELECT name FROM saved_searches")]


def test_starting_over_twice_keeps_the_copy_that_has_something_in_it(
    client: TestClient, settings: Settings
) -> None:
    change_everything(client)
    start_over(client)

    start_over(client)

    assert copied_searches(settings) == ["Mine"]


@pytest.mark.parametrize("change", ["favorite", "missing", "mark", "list", "edit"])
def test_anything_that_a_user_did_since_makes_a_new_copy(
    client: TestClient, settings: Settings, art_root: Path, change: str
) -> None:
    change_everything(client)
    start_over(client)
    first = client.get("/api/art").json()["items"][0]
    work = first["id"]
    if change in ("favorite", "missing"):
        client.put(f"/api/art/{work}/favorite", json={"favorite": True})
        if change == "missing":
            (art_root / first["relative_path"]).unlink()
            assert rescan(client)["total"] == 2
    elif change == "mark":
        mark_folders(client, {"Albums": "art"})
    elif change == "list":
        add(client, "tags", "Only mine")
    elif change == "edit":
        edited = client.patch(f"/api/art/{work}", json={"title": "Mine now"})
        assert edited.is_success, edited.text

    start_over(client, total=2 if change == "missing" else 3)

    assert copied_searches(settings) == []
    assert client.get("/api/scan/status").json()["missing"] == 0


def test_when_something_else_cannot_be_removed_it_says_so_and_can_be_tried_again(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    change_everything(client)

    def refuse(_: object) -> None:
        raise PermissionError

    with monkeypatch.context() as patched:
        patched.setattr(SettingsFile, "remove", refuse)
        failed = client.post("/api/start-over", json={"settings_too": True})
    assert failed.status_code == 500
    assert failed.json()["detail"] == {"code": "not-everything-removed", "values": {}}

    start_over(client, settings_too=True)

    assert client.get("/api/first-setup").json()["finished"] is False
    assert copied_searches(settings) == ["Mine"]


def test_the_curators_log_is_emptied_and_stays_on(
    client: TestClient, settings: Settings
) -> None:
    client.put("/api/curator/log", json={"on": True})
    CuratorLog(settings.data_dir).keep(LoggedTask("a1", 1.0, "Old work", "Done", 2.0))
    assert len(client.get("/api/curator/log").json()["tasks"]) == 1

    start_over(client)

    assert client.get("/api/curator/log").json() == {"on": True, "tasks": []}


def test_a_model_from_the_environment_does_not_come_back(settings: Settings) -> None:
    """As when a user removes the model."""
    given = replace(
        settings, curator_address="http://127.0.0.1:9/v1", curator_model="given"
    )
    with TestClient(create_app(given)) as client:
        wait_for_initial_scan(client)
        assert client.get("/api/curator/model").json()["model"] == "given"

        start_over(client, settings_too=True)

        assert client.get("/api/curator/model").json()["model"] == ""


def test_the_art_and_the_thumbnails_stay_as_they_are(
    client: TestClient, settings: Settings, art_root: Path
) -> None:
    for item in client.get("/api/art").json()["items"]:
        assert client.get(item["thumbnail_url"]).status_code == 200
    art = file_snapshot(art_root)
    made = {path: path.stat().st_mtime_ns for path in cache_files(settings)}
    assert made

    start_over(client)
    for item in client.get("/api/art").json()["items"]:
        assert client.get(item["thumbnail_url"]).status_code == 200

    assert {path: path.stat().st_mtime_ns for path in cache_files(settings)} == made
    assert file_snapshot(art_root) == art


def fill_in_settings(client: TestClient, data_dir: Path, tv: FakeFrame) -> None:
    """Have a file with settings of every kind, and one from before an upgrade."""
    stored(data_dir)
    connect(client, tv)
    contact = client.put("/api/lookup/contact", json={"address": "me@example.org"})
    assert contact.is_success, contact.text
    switched = client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    assert switched.is_success, switched.text
    (data_dir / "sources-before-upgrade.json").write_text("[]", encoding="utf-8")


def settings_files(data_dir: Path) -> set[str]:
    return {path.name for path in data_dir.glob("*.json")} - {"wikiart_hour.json"}


def test_settings_and_keys_stay_unless_they_are_to_go(
    client: TestClient, settings: Settings, living_room: FakeFrame
) -> None:
    fill_in_settings(client, settings.data_dir, living_room)
    before = {name: (settings.data_dir / name).read_bytes() for name in SETTINGS_FILES}

    start_over(client)

    after = {name: (settings.data_dir / name).read_bytes() for name in SETTINGS_FILES}
    assert after == before
    assert len(household(client)["frames"]) == 1


def test_settings_and_keys_go_when_asked_to(
    client: TestClient, settings: Settings, living_room: FakeFrame
) -> None:
    fill_in_settings(client, settings.data_dir, living_room)
    client.put("/api/curator/log", json={"on": True})

    start_over(client, settings_too=True)

    assert settings_files(settings.data_dir) == set()
    assert household(client)["frames"] == []
    assert client.get("/api/curator/model").json()["connected"] is False
    assert not (settings.data_dir / "curator_log").exists()
    # And Artwall goes on, so that everything can be filled in anew.
    connect(client, living_room)
    assert len(household(client)["frames"]) == 1


def test_web_search_goes_with_the_settings_but_the_count_of_the_month_stays(
    client: TestClient, settings: Settings
) -> None:
    """Starting over does not give more searches than Tavily does."""
    store = WebSettingsStore(settings.data_dir)
    store.change(lambda now: now.connected_to("tavily", "tvly-secret"))
    web = client.app.state.curator.library.web  # type: ignore[attr-defined]
    web.count.take("tavily", 900)

    start_over(client)
    kept = client.get("/api/web-search").json()
    assert (kept["enabled"], kept["used_this_month"]) == (True, 1)

    start_over(client, settings_too=True)
    after = client.get("/api/web-search").json()
    assert (after["enabled"], after["has_key"]) == (False, False)
    assert after["used_this_month"] == 1


def test_frames_that_cannot_be_read_go_too(
    settings: Settings, client_factory: ClientFactory
) -> None:
    settings.data_dir.mkdir()
    (settings.data_dir / "frames.json").write_text("{broken", encoding="utf-8")
    with client_factory() as client:
        start_over(client, settings_too=True)

        assert household(client)["frames"] == []
    assert not (settings.data_dir / "frames.json").exists()


def test_without_a_copy_nothing_changes(client: TestClient, settings: Settings) -> None:
    change_everything(client)
    # As a disk that is full, it does not take the copy.
    (settings.data_dir / COPY_NAME).mkdir()

    refused = client.post("/api/start-over", json={"settings_too": True})

    assert refused.status_code == 500
    assert refused.json()["detail"] == {"code": "catalog-not-copied", "values": {}}
    assert len(favorites(client)) == 1
    assert client.get("/api/first-setup").json()["finished"] is True


@pytest.mark.parametrize("body", [{}, {"settings_too": "yes"}, {"settings": True}])
def test_it_has_to_be_told_whether_the_settings_go(
    client: TestClient, body: dict[str, object]
) -> None:
    change_everything(client)

    refused = client.post("/api/start-over", json=body)

    assert refused.status_code == 422
    assert {one["code"] for one in refused.json()["detail"]} == {"not-accepted"}
    assert len(favorites(client)) == 1


def test_a_restart_goes_on_with_the_new_catalog(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        change_everything(client)
        start_over(client)

    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        assert client.get("/api/art").json()["total"] == 3
        assert favorites(client) == []


def test_the_language_only_goes_with_the_settings(
    client: TestClient, settings: Settings
) -> None:
    speak(client, "nl")

    start_over(client)

    assert language(client)["chosen"] == "nl"
    assert client.get("/api/first-setup").json()["asks_language"] is False
    assert "haven" in names(lists(client), "tags")
    assert client.get("/api/scan/status").json()["language"] == "nl"

    start_over(client, settings_too=True)

    assert language(client)["chosen"] == "en"
    assert client.get("/api/first-setup").json()["asks_language"] is True
    assert "harbour" in names(lists(client), "tags")
    assert client.get("/api/scan/status").json()["language"] == "en"
    assert not (settings.data_dir / "language.json").exists()
