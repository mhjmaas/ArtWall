"""Adding a picture to a folder: the file, the work, and saving it only once."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory, rescan, wait_for_initial_scan
from support.file_name_requests import hang_paintings
from support.files import file_snapshot
from support.list_requests import add, rename
from support.pictures_to_add import (
    ADDRESS,
    folders,
    hidden_files,
    picture,
    save,
    saved,
    sent,
    waiting_files,
)


def test_a_picture_hangs_with_its_file_as_it_was(
    client: TestClient, settings: Settings
) -> None:
    content = picture()
    before = client.get("/api/scan/status").json()
    id = sent(client, content, "Harbor.jpg")["id"]
    answer = saved(client, id, "Albums")
    work = answer["artwork"]
    assert work["relative_path"] == "Albums/Harbor.jpg"
    assert work["title"] == "Harbor"
    assert answer["already"] is False
    assert answer["waits"] is False
    assert (settings.art_root / "Albums/Harbor.jpg").read_bytes() == content
    paths = [one["relative_path"] for one in client.get("/api/art").json()["items"]]
    assert paths == [
        "Albums/Dawn.jpg",
        "Albums/Harbor.jpg",
        "Albums/Sunset_One.jpg",
        "Albums/Nested/Blue-Ray.png",
    ]
    after = client.get("/api/scan/status").json()
    assert after["committed_at"] == before["committed_at"]
    assert after["count"] == before["count"] + 1
    assert after["snapshot"] == before["snapshot"] + 1
    assert hidden_files(settings.art_root) == []
    assert [path.name for path in waiting_files(settings)] == ["about.json"]


def everything(client: TestClient) -> dict[str, Any]:
    """Return all that the API tells about the catalog, but not when it changed."""
    wall = client.get("/api/art", params={"limit": 100}).json()
    sections = client.get("/api/art/sections").json()
    status = client.get("/api/scan/status").json()
    options = client.get("/api/art/options").json()
    options.pop("snapshot")
    return {
        "works": [client.get(f"/api/art/{one['id']}").json() for one in wall["items"]],
        "total": wall["total"],
        "sections": sections["sections"],
        "options": options,
        "folders": client.get("/api/folders").json(),
        "lists": client.get("/api/lists").json(),
        "names": client.get("/api/file-names").json(),
        "found": [
            [
                one["id"]
                for one in client.get("/api/art", params={"q": q}).json()["items"]
            ]
            for q in ("harbor", "albums", "monet")
        ],
        "counts": [status[name] for name in ("count", "missing", "missing_copies")],
    }


def described(title: str | None, artist: str | None) -> bytes:
    """Return a photo with details, taken in 2024."""
    exif = Image.Exif()
    if title:
        exif[270] = title
    if artist:
        exif[315] = artist
    exif[40094] = "Sea;Boats".encode("utf-16-le")
    exif[306] = "2024:05:06 07:08:09"
    return picture(exif=exif)


@pytest.mark.parametrize("folder", ["", "Albums", "Albums/Nested"])
@pytest.mark.parametrize(
    ("name", "title", "artist"),
    [
        ("Harbor 10.jpg", None, None),
        ("Claude Monet - Harbor (1872).jpg", None, None),
        ("Claude Monet - Harbor.jpg", "At Sea", "Somebody"),
        ("Aaa.jpg", "At Sea", None),
    ],
)
def test_the_catalog_is_as_after_a_scan_of_the_same_files(
    settings: Settings, tmp_path: Path, folder: str, name: str, title: str, artist: str
) -> None:
    hang_paintings(settings.art_root)  # So that names of files are read.
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        id = sent(client, described(title, artist), name)["id"]
        work = saved(client, id, folder, "other")["artwork"]
        added = everything(client)
        rescan(client)
        assert everything(client) == added
    fresh = replace(settings, data_dir=tmp_path / "fresh")
    with TestClient(create_app(fresh)) as client:
        wait_for_initial_scan(client)
        scanned = everything(client)
    # The date of the photo is no year of the work, and the user chose the kind.
    for one in (*added["works"], *scanned["works"]):
        if one["id"] == work["id"]:
            for left_out in ("year", "origins"):
                one.pop(left_out)
    for found in (added, scanned):
        found["options"].pop("years", None)
        for one in found["folders"]["folders"]:
            one.pop("own")
    assert added == scanned
    if "1872" in name:
        assert work["year"] == 1872
        assert (work["title"], work["artist"]) == ("Harbor", "Claude Monet")
    else:
        assert work["year"] is None


def test_a_tag_gets_the_name_that_the_user_gave_it(client: TestClient) -> None:
    add(client, "tags", "Sea")
    rename(client, "tags", "Sea", "Ocean")
    id = sent(client, described("At Sea", None))["id"]
    assert saved(client, id)["artwork"]["tags"] == [
        "Ocean",
        "boats",
    ]  # As the list has it.


def test_an_empty_art_root_gets_its_first_picture(
    settings: Settings, tmp_path: Path
) -> None:
    empty = replace(settings, art_root=tmp_path / "empty")
    empty.art_root.mkdir()
    with TestClient(create_app(empty)) as client:
        wait_for_initial_scan(client)
        assert list(folders(client)) == [""]
        saved(client, sent(client, picture())["id"], "")
        assert client.get("/api/art").json()["total"] == 1
        added = client.get("/api/art").json()["items"]
        assert rescan(client)["items"] == added


def test_saving_again_gives_the_same_work(
    client: TestClient, settings: Settings
) -> None:
    id = sent(client, picture())["id"]
    first = saved(client, id)
    before = file_snapshot(settings.art_root)
    # The page goes away, and lets go of the picture.
    assert client.delete(f"{ADDRESS}/{id}").status_code == 204
    again = saved(client, id, "Albums/Nested")
    assert again["already"] is True
    assert again["artwork"] == first["artwork"]
    assert file_snapshot(settings.art_root) == before


def test_saving_again_after_a_restart_gives_the_same_work(
    client_factory: ClientFactory,
) -> None:
    with client_factory() as client:
        id = sent(client, picture())["id"]
        first = saved(client, id)["artwork"]["id"]
    with client_factory() as client:
        again = saved(client, id)
        assert (again["artwork"]["id"], again["already"]) == (first, True)


def test_two_requests_at_once_give_one_work(
    client: TestClient, settings: Settings
) -> None:
    id = sent(client, picture())["id"]
    with ThreadPoolExecutor(4) as together:
        answers = list(together.map(lambda _: saved(client, id), range(4)))
    assert sorted(one["already"] for one in answers) == [False, True, True, True]
    assert len({one["artwork"]["id"] for one in answers}) == 1
    assert len(list(settings.art_root.rglob("Harbor*"))) == 1


def test_the_very_same_file_leads_to_the_work_that_is_there(
    client: TestClient, settings: Settings
) -> None:
    content = (settings.art_root / "Albums/Dawn.jpg").read_bytes()
    answer = saved(client, sent(client, content, "Other.jpg")["id"], "Albums/Nested")
    assert answer["already"] is True
    assert answer["artwork"]["relative_path"] == "Albums/Dawn.jpg"
    assert not (settings.art_root / "Albums/Nested/Other.jpg").exists()


def test_the_file_of_a_missing_work_is_refused(
    client: TestClient, settings: Settings
) -> None:
    dawn = settings.art_root / "Albums/Dawn.jpg"
    content = dawn.read_bytes()
    dawn.unlink()
    rescan(client)
    answer = save(client, sent(client, content)["id"])
    assert answer.status_code == 409
    assert answer.json()["detail"] == {
        "kind": "missing-work",
        "message": "Artwall knows this picture as a missing work. Copy the file into"
        " your art folder to bring it back.",
    }
    assert client.get("/api/scan/status").json()["missing"] == 1


def test_a_copy_that_was_missing_belongs_to_the_picture_with_its_content(
    client: TestClient, settings: Settings
) -> None:
    """Its work went on with other content while the copy was away."""
    art_root = settings.art_root
    first, copy = art_root / "Albums/Dawn.jpg", art_root / "Albums/Nested/Dawn.jpg"
    content = first.read_bytes()
    copy.write_bytes(content)
    rescan(client)
    copy.unlink()
    rescan(client)
    first.write_bytes(picture())
    rescan(client)
    saved(client, sent(client, content, "Early.jpg")["id"])
    added = everything(client)
    rescan(client)
    assert everything(client) == added


def test_the_curator_takes_it_after_curate_again_and_before_the_rest(
    client: TestClient,
) -> None:
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    client.put("/api/folders/mark", json={"folder": "", "kind": "art"})
    early = saved(client, sent(client, picture(), "Early.jpg")["id"], kind=None)
    assert early["waits"] is False
    assert early["artwork"]["curation_status"] == "not-curated"
    queue.start_run()
    works = client.get("/api/art").json()["items"]
    dawn = next(one["id"] for one in works if one["title"] == "Dawn")
    queue.add([dawn], "first")
    added = saved(client, sent(client, picture())["id"], kind=None)
    assert added["waits"] is True
    assert added["artwork"]["curation_status"] == "waiting"
    other = saved(client, sent(client, picture())["id"], kind="other")
    assert other["waits"] is False
    assert other["artwork"]["curation_status"] == "not-curated"
    waiting = [one.artwork_id for one in queue.take(10)]
    assert waiting[:2] == [dawn, added["artwork"]["id"]]
    assert len(waiting) == 5
    assert other["artwork"]["id"] not in waiting
