"""Adding the file of a missing work brings the work back, with everything that is
stored about it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.curation import Curation
from artwall.core.config import Settings
from support.client import rescan
from support.copies import missing, missing_from
from support.edit_requests import BLUE_RAY, SUNSET, USER, detail
from support.edit_requests import save as edit
from support.files import make_image
from support.pictures_to_add import (
    delete_unnoticed,
    lose,
    mark,
    name_for,
    picture,
    put,
    save,
    saved,
    sent,
)

DETAILS: dict[str, Any] = {
    "title": "Mine",
    "artist": "Jan Étienne",
    "year": 1887,
    "style": "Cubism",
    "description": "Ships that leave.",
    "tags": ["Regattas", "Sea"],
    "collections": ["Top 10"],
}
FULL = {"left": 0, "top": 0.125, "width": 1, "height": 0.75}


def _add(client: TestClient, content: bytes, **wanted: Any) -> Any:
    answer = put(client, sent(client, content)["id"], **wanted)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _refusal(client: TestClient, content: bytes, **wanted: Any) -> str:
    answer = put(client, sent(client, content)["id"], **wanted)
    assert answer.status_code in (409, 422), answer.text
    code: str = answer.json()["detail"]["code"]
    return code


@pytest.fixture
def lost(client: TestClient, art_root: Path) -> tuple[dict[str, Any], bytes]:
    """A missing work of which much is stored, and its file."""
    mark(client, "", "art")
    earlier = detail(client, BLUE_RAY)["id"]
    (art_root / BLUE_RAY).write_bytes(picture("PNG"))
    rescan(client)
    edit(client, DETAILS, BLUE_RAY)
    work = edit(client, {"tags": ["Regattas"], "artist": None}, BLUE_RAY)
    client.put(f"/api/art/{work['id']}/favorite", json={"favorite": True})
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(work["id"], Curation("curated", "A note."))
    work = detail(client, BLUE_RAY)
    assert client.get(f"/api/art/position?id={earlier}").json()["id"] == work["id"]
    return {**work, "earlier": earlier}, lose(client, art_root, BLUE_RAY)


def test_everything_that_is_stored_comes_back(
    client: TestClient, art_root: Path, lost: tuple[dict[str, Any], bytes]
) -> None:
    work, content = lost
    before = client.get("/api/scan/status").json()
    answer = _add(client, content, folder="Albums", returns=True)
    assert (answer["already"], answer["returned"]) == (False, True)
    back = answer["artwork"]
    # A name from what is in the form.
    assert back["relative_path"] == "Albums/Harbor.png"
    assert (art_root / "Albums/Harbor.png").read_bytes() == content
    of_the_file = {"relative_path", "folder", "filename", "modified_at", "places"}
    for name in work.keys() - of_the_file - {"earlier"}:
        assert back[name] == work[name], name
    assert back["favorite"] is True
    assert back["curators_notes"] == "A note."
    assert missing(client) == (0, 0)
    found = client.get(f"/api/art/position?id={work['earlier']}").json()
    assert found["id"] == back["id"]
    after = client.get("/api/scan/status").json()
    assert after["committed_at"] == before["committed_at"]


def test_what_the_user_changed_is_theirs(
    client: TestClient, lost: tuple[dict[str, Any], bytes]
) -> None:
    work, content = lost
    changes = {"title": "At Sea", "tags": ["Regattas", "dusk"]}
    back = _add(client, content, details=changes)["artwork"]
    assert (back["title"], back["origins"]["title"]) == ("At Sea", USER)
    assert back["tags"] == ["Regattas", "dusk"]
    assert back["removed_tags"] == work["removed_tags"] == ["Sea"]
    for name in ("artist", "year", "style", "description", "collections"):
        assert back[name] == work[name]
        assert back["origins"][name] == work["origins"][name]


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({}, "curated"),
        ({"title": "At Sea"}, "curated"),
        ({"artist": "Ada"}, "checked-by-you"),
    ],
)
def test_it_is_only_checked_when_the_user_changed_it_and_all_is_filled_in(
    client: TestClient,
    lost: tuple[dict[str, Any], bytes],
    changes: dict[str, Any],
    status: str,
) -> None:
    back = _add(client, lost[1], details=changes)["artwork"]
    assert back["curation_status"] == status


def test_a_complete_work_that_nobody_changed_keeps_its_status(
    client: TestClient, art_root: Path
) -> None:
    mark(client, "", "art")
    curation = Curation("curated", "A note.")
    work = edit(client, DETAILS, BLUE_RAY)
    client.app.state.catalog.save_curation(work["id"], curation)  # type: ignore[attr-defined]
    content = lose(client, art_root, BLUE_RAY)
    assert _add(client, content)["artwork"]["curation_status"] == "curated"


def test_art_that_is_not_curated_waits_for_the_curator(
    client: TestClient, art_root: Path
) -> None:
    """Also when it waited as it went missing."""
    mark(client, "", "art")
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    queue.start_run()
    assert detail(client, BLUE_RAY)["curation_status"] == "waiting"
    content = lose(client, art_root, BLUE_RAY)
    told = sent(client, content)
    assert told["known"]["artwork"]["curation_status"] == "not-curated"
    answer = saved(client, told["id"], kind="art")
    assert answer["waits"] is True
    assert queue.take(1)[0].artwork_id == answer["artwork"]["id"]


def test_the_kind_that_the_user_chose_comes_back(
    client: TestClient, art_root: Path
) -> None:
    """Without asking again, also where nobody marked the folder."""
    edit(client, {"kind": "art"}, BLUE_RAY)
    content = lose(client, art_root, BLUE_RAY)
    back = _add(client, content)["artwork"]
    assert (back["kind"], back["origins"]["kind"]) == ("art", USER)
    # Unless the user takes it back.
    content = lose(client, art_root, back["relative_path"])
    mark(client, "", "other")
    assert _add(client, content, kind=None)["artwork"]["kind"] == "other"


@pytest.mark.parametrize("kind", ["ai-image", "other"])
def test_it_does_not_become_art_in_an_art_folder(
    client: TestClient, art_root: Path, kind: str
) -> None:
    mark(client, "Albums/Nested", kind)
    mark(client, "Albums", "art")
    client.app.state.catalog.queue.start_run()  # type: ignore[attr-defined]
    content = lose(client, art_root, BLUE_RAY)
    answer = _add(client, content)
    assert (answer["artwork"]["kind"], answer["waits"]) == (kind, False)
    assert missing_from(answer["artwork"]) == [BLUE_RAY]
    content = lose(client, art_root, answer["artwork"]["relative_path"])
    answer = _add(client, content, kind="art")
    assert (answer["artwork"]["kind"], answer["waits"]) == ("art", True)


@pytest.mark.parametrize("new", [False, True])
def test_where_nobody_marked_the_folder_only_art_is_asked_about(
    client: TestClient, art_root: Path, new: bool
) -> None:
    where = {"folder": "", "new_folder": "Klee"} if new else {"folder": "Albums"}
    mark(client, "Albums/Nested", "art")
    content = lose(client, art_root, BLUE_RAY)
    refused = "holds-missing" if new else "kind-missing"
    assert _refusal(client, content, **where) == refused
    assert missing(client) == (1, 0)
    assert not (art_root / "Klee").exists()
    # The folder is marked by what the user says it holds.
    said = {"holds": "other"} if new else {"kind": "other"}
    back = _add(client, content, **where, **said)["artwork"]
    assert back["kind"] == "other"


def test_an_ai_image_is_one_where_nobody_marked_the_folder(
    client: TestClient, art_root: Path
) -> None:
    mark(client, "Albums/Nested", "ai-image")
    content = lose(client, art_root, BLUE_RAY)
    back = _add(client, content, folder="", new_folder="Klee")["artwork"]
    assert back["kind"] == "ai-image"
    assert "kind" in back and back["origins"]["kind"] is None


@pytest.mark.parametrize("noticed", [True, False])
@pytest.mark.parametrize("new", [False, True])
def test_an_ai_image_that_was_alone_in_its_folder_stays_one(
    client: TestClient, art_root: Path, noticed: bool, new: bool
) -> None:
    """Under the same name, a scan would take the folder for a renamed one."""
    mark(client, "", "art")
    mark(client, "Albums/Nested", "ai-image")
    client.app.state.catalog.queue.start_run()  # type: ignore[attr-defined]
    delete = lose if noticed else delete_unnoticed
    content = delete(client, art_root, BLUE_RAY)
    id = sent(client, content, "Blue-Ray.png")["id"]
    where = {"folder": "", "new_folder": "Klee"} if new else {"folder": "Albums"}
    answer = put(client, id, **where).json()
    assert (answer["artwork"]["kind"], answer["waits"]) == ("ai-image", False)
    assert missing_from(answer["artwork"]) == [BLUE_RAY]
    rescan(client)
    kept = detail(client, answer["artwork"]["relative_path"])
    assert kept["kind"] == "ai-image"


def test_adding_never_carries_a_mark_to_the_folder(
    client: TestClient, art_root: Path
) -> None:
    """The user saw "Other, as the folder around it". A scan takes a folder of which all
    files are found in another one for a renamed folder."""
    mark(client, "", "other")
    mark(client, "Albums/Nested", "art")
    content = lose(client, art_root, BLUE_RAY)
    (art_root / BLUE_RAY).parent.rmdir()
    id = sent(client, content, "Blue-Ray.png")["id"]
    answer = put(client, id, "", new_folder="Klee")
    assert answer.json()["artwork"]["relative_path"] == "Klee/Blue-Ray.png"
    assert answer.json()["artwork"]["kind"] == "other"


def test_a_crop_leaves_the_work_missing(client: TestClient, art_root: Path) -> None:
    edit(client, {"title": "Mine"}, BLUE_RAY)
    content = lose(client, art_root, BLUE_RAY)
    answer = saved(client, sent(client, content)["id"], crop=FULL)
    assert answer["returned"] is False
    assert answer["artwork"]["title"] == "Harbor"
    assert missing(client) == (1, 0)


def test_the_same_crop_brings_back_the_crop_that_went_missing(
    client: TestClient, art_root: Path
) -> None:
    """The form knows nothing of it, so no stored name is lost by that."""
    content = picture(size=(320, 240))
    first = saved(client, sent(client, content)["id"], crop=FULL, tags=["Sea"])
    lose(client, art_root, first["artwork"]["relative_path"])
    again = saved(client, sent(client, content)["id"], crop=FULL, tags=["dusk"])
    assert again["returned"] is True
    assert again["artwork"]["id"] == first["artwork"]["id"]
    assert again["artwork"]["tags"] == ["Sea", "dusk"]


def test_a_crop_of_a_work_that_hangs_is_a_work_of_its_own(
    client: TestClient, art_root: Path
) -> None:
    sunset = edit(client, {"title": "Mine"})
    content = (art_root / SUNSET).read_bytes()
    crop = saved(client, sent(client, content)["id"], crop=FULL)
    assert (crop["already"], crop["returned"]) == (False, False)
    assert crop["artwork"]["id"] != sunset["id"]
    assert detail(client) == sunset


def test_a_work_whose_only_file_was_just_deleted_keeps_its_details(
    client: TestClient, art_root: Path
) -> None:
    """Before any scan. The name of the file is free again."""
    work = edit(client, {"title": "Mine", "kind": "art"}, BLUE_RAY)
    content = delete_unnoticed(client, art_root, BLUE_RAY)
    id = sent(client, content, "Blue-Ray.png")["id"]
    assert name_for(client, id, "Albums/Nested")["name"] == "Blue-Ray.png"
    answer = put(client, id, "Albums/Nested", returns=True)
    back = answer.json()["artwork"]
    left_out = {"modified_at"}
    assert {name: back[name] for name in back.keys() - left_out} == {
        name: work[name] for name in work.keys() - left_out
    }
    assert client.get("/api/art").json()["total"] == 3
    assert missing(client) == (0, 0)


def test_the_name_follows_what_is_stored(client: TestClient, art_root: Path) -> None:
    edit(client, {"title": "Mine", "artist": "Ada", "year": 1901}, BLUE_RAY)
    content = lose(client, art_root, BLUE_RAY)
    id = sent(client, content)["id"]
    assert name_for(client, id)["name"] == "Ada - Mine (1901).png"
    assert name_for(client, id, title="Sea")["name"] == "Ada - Sea (1901).png"
    assert name_for(client, id, cropped=True)["name"] == "Harbor.jpg"


def test_a_picture_that_hangs_can_be_asked_for_a_name(client: TestClient) -> None:
    """The page asks in the second step, whatever is known."""
    content = client.get(detail(client)["original_url"]).content
    id = sent(client, content, "Sea.jpg")["id"]
    assert name_for(client, id)["name"] == "Sea.jpg"


def test_a_work_that_turned_up_meanwhile_is_not_changed(
    client: TestClient, art_root: Path
) -> None:
    edit(client, {"title": "Mine"}, BLUE_RAY)
    content = lose(client, art_root, BLUE_RAY)
    id = sent(client, content)["id"]
    (art_root / BLUE_RAY).write_bytes(content)
    rescan(client)
    work = detail(client, BLUE_RAY)
    answer = saved(client, id, title="At Sea")
    assert (answer["already"], answer["returned"]) == (True, False)
    assert answer["artwork"] == work == detail(client, BLUE_RAY)
    assert client.get("/api/art").json()["total"] == 3


def test_it_is_told_when_the_form_started_with_something_else(
    client: TestClient, art_root: Path, settings: Settings
) -> None:
    content = (art_root / BLUE_RAY).read_bytes()
    id = sent(client, content)["id"]
    lose(client, art_root, BLUE_RAY)
    answer = put(client, id, kind="art", returns=False)
    assert answer.status_code == 409
    assert answer.json()["detail"]["code"] == "known-otherwise"
    assert missing(client) == (1, 0)
    told = {"works": 1, "copies": 0}
    assert client.delete("/api/scan/missing", params=told).is_success
    answer = put(client, id, kind="art", returns=True)
    assert answer.json()["detail"]["code"] == "known-otherwise"
    assert save(client, id).json()["returned"] is False


def test_other_works_keep_their_order(client: TestClient, art_root: Path) -> None:
    for name in ("Aaa", "Mmm", "Zzz"):
        make_image(art_root / f"Albums/{name}.png", (len(name), ord(name[0]), 1))
    rescan(client)
    content = delete_unnoticed(client, art_root, "Albums/Mmm.png")
    saved(client, sent(client, content, "Eee.png")["id"])

    def paths() -> list[str]:
        items = client.get("/api/art").json()["items"]
        return [one["relative_path"] for one in items]

    now = paths()
    assert now.index("Albums/Dawn.jpg") + 1 == now.index("Albums/Eee.png")
    saved(client, sent(client, picture(), "Nnn.jpg")["id"])
    now = paths()
    rescan(client)
    assert paths() == now
