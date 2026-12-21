"""API coverage for sending artwork to simulated Frames over real sockets."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.config import Settings
from support.fake_frame import ART_STORE_PICTURE, MAT_COLORS, FakeFrame, running
from support.files import file_snapshot
from support.frame_requests import (
    checked,
    connect,
    frame_of,
    problem_of,
    send,
    wait_until,
    works,
)


def test_a_work_is_sent_shown_and_told(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """Art mode was off, and the TV confirms what it shows."""
    frame_id = connect(client, living_room, "Living Room Frame")
    before = file_snapshot(settings.art_root / "Albums")
    work = works(client)[0]

    response = send(client, frame_id, work["id"], "shadowbox_polar")

    assert response.status_code == 200, response.text
    assert response.json() == {
        "practice": False,
        "message": "Now on the Living Room Frame.",
    }
    (upload,) = living_room.uploads
    assert living_room.current == upload.content_id
    assert living_room.art_mode
    assert (upload.mat, upload.file_type) == ("shadowbox_polar", "jpg")
    frame = frame_of(client, frame_id)
    assert frame["shows"]["id"] == work["id"]
    assert (frame["works"], frame["state"]) == (1, "connected")
    assert file_snapshot(settings.art_root / "Albums") == before


def test_the_dot_goes_when_the_tv_shows_something_else(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room)
    send(client, frame_id, works(client)[0]["id"])

    living_room.current = ART_STORE_PICTURE
    assert checked(client, frame_id)["shows"] is None
    living_room.current = living_room.uploads[0].content_id
    assert checked(client, frame_id)["shows"] is not None
    living_room.art_mode = False
    assert checked(client, frame_id)["shows"] is None


def test_the_mats_are_the_ones_of_the_tv(
    client: TestClient, living_room: FakeFrame
) -> None:
    """With its own colors and IDs, and without mats that crop or divide a work."""
    frame_id = connect(client, living_room)

    sender = client.get("/api/sender", params={"frame": frame_id}).json()

    assert sender["practice"] is False
    assert [(one["id"], one["name"]) for one in sender["mat_types"]] == [
        ("modernthin", "Thin"),
        ("modern", "Medium"),
        ("shadowbox", "Shadowbox"),
        ("modernwide", "Wide"),
        ("flexible", "Flexible"),
    ]
    assert sender["mat_types"][-1]["width_percent"] is None
    colors = [one["id"] for one in sender["mat_colors"]]
    assert colors[0] == "polar"
    assert sorted(colors) == sorted(MAT_COLORS)
    names = {one["id"]: one["name"] for one in sender["mat_colors"]}
    assert (names["burgandy"], names["redorange"]) == ("Burgundy", "Red orange")
    values = {one["id"]: one["value"] for one in sender["mat_colors"]}
    assert values["burgandy"] == "#62272e"

    sent = send(client, frame_id, works(client)[0]["id"], "modernwide_burgandy")
    assert sent.status_code == 200, sent.text
    assert living_room.uploads[0].mat == "modernwide_burgandy"


def test_a_tv_without_a_list_of_mats_has_none_to_offer(
    client: TestClient, living_room: FakeFrame
) -> None:
    living_room.mats = False
    frame_id = connect(client, living_room)

    sender = client.get("/api/sender", params={"frame": frame_id}).json()

    assert (sender["mat_types"], sender["mat_colors"]) == ([], [])
    work_id = works(client)[0]["id"]
    assert send(client, frame_id, work_id, "shadowbox_polar").status_code == 422
    assert send(client, frame_id, work_id).status_code == 200


def test_a_refused_form_of_showing_is_followed_by_the_next(
    client: TestClient, living_room: FakeFrame
) -> None:
    living_room.refused_categories = {"MY-C0002"}
    frame_id = connect(client, living_room)

    assert send(client, frame_id, works(client)[0]["id"]).status_code == 200
    assert living_room.current == living_room.uploads[0].content_id


def test_the_same_work_with_the_same_mat_is_not_sent_again(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room)
    # The first two are copies of one file, which are the same picture on the TV.
    first, copy, second = (one["id"] for one in works(client))
    send(client, frame_id, first, "shadowbox_polar")
    send(client, frame_id, second, "shadowbox_polar")

    assert send(client, frame_id, first, "shadowbox_polar").status_code == 200
    assert living_room.current == living_room.uploads[0].content_id
    assert len(living_room.uploads) == 2
    send(client, frame_id, copy, "shadowbox_polar")
    assert len(living_room.uploads) == 2
    assert frame_of(client, frame_id)["shows"]["id"] == copy

    send(client, frame_id, first, "shadowbox_black")
    assert len(living_room.uploads) == 3

    del living_room.pictures[living_room.uploads[2].content_id]
    send(client, frame_id, first, "shadowbox_black")
    assert len(living_room.uploads) == 4


def test_pressing_twice_sends_once(client: TestClient, living_room: FakeFrame) -> None:
    living_room.upload_gate = threading.Event()
    frame_id = connect(client, living_room)
    work_id = works(client)[0]["id"]

    with ThreadPoolExecutor(2) as pool:
        both = [pool.submit(send, client, frame_id, work_id) for _ in range(2)]
        # While it is sent to, a check does not wait for that.
        assert checked(client, frame_id)["name"]
        living_room.upload_gate.set()
        assert [one.result().status_code for one in both] == [200, 200]

    assert len(living_room.uploads) == 1


def test_frames_do_not_wait_for_each_other(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame
) -> None:
    living_room.upload_gate = threading.Event()
    slow, quick = connect(client, living_room), connect(client, bedroom)
    work_id = works(client)[0]["id"]

    with ThreadPoolExecutor(1) as pool:
        waiting = pool.submit(send, client, slow, work_id)
        assert send(client, quick, work_id).status_code == 200
        assert not waiting.done()
        living_room.upload_gate.set()
        assert waiting.result().status_code == 200


def test_a_sleeping_tv_is_woken(
    client: TestClient, living_room: FakeFrame, woken: list[str]
) -> None:
    frame_id = connect(client, living_room)
    living_room.power = "standby"

    assert send(client, frame_id, works(client)[0]["id"]).status_code == 200
    assert woken == ["AA:BB:CC:DD:EE:01"]
    assert living_room.keys == ["KEY_POWER"]


def test_a_tv_that_stays_asleep_has_to_be_turned_on(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room)
    living_room.power, living_room.wakes = "standby", False

    asleep = send(client, frame_id, works(client)[0]["id"])

    assert problem_of(asleep) == "asleep"
    assert "Turn it on" in asleep.json()["detail"]["advice"]
    assert living_room.uploads == []


@pytest.mark.parametrize(
    ("changes", "kind"),
    [
        ({"refuses": {"send_image"}}, "refused"),
        ({"refused_categories": {"MY-C0002", None}}, "refused"),
        ({"ignores_showing": True}, "not-shown"),
        ({"silent_on": {"get_content_list"}}, "slow"),
        ({"accepted": set(), "answer": "deny"}, "forgotten"),
        ({"device_id": "uuid:neighbors"}, "other-tv"),
    ],
)
def test_each_failure_has_its_own_words(
    client: TestClient,
    living_room: FakeFrame,
    changes: dict[str, object],
    kind: str,
) -> None:
    frame_id = connect(client, living_room)
    for name, value in changes.items():
        setattr(living_room, name, value)

    assert problem_of(send(client, frame_id, works(client)[0]["id"])) == kind
    assert frame_of(client, frame_id)["shows"] is None


def test_a_tv_that_does_not_answer(client: TestClient, bedroom: FakeFrame) -> None:
    """Another one can be sent to meanwhile."""
    with running(FakeFrame()) as gone:
        lost = connect(client, gone)
    there = connect(client, bedroom)
    work_id = works(client)[0]["id"]

    assert problem_of(send(client, lost, work_id)) == "silent"
    assert send(client, there, work_id).status_code == 200


def test_a_missing_original_is_told(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    frame_id = connect(client, living_room)
    work = works(client)[0]
    (settings.art_root / work["relative_path"]).unlink()

    assert problem_of(send(client, frame_id, work["id"])) == "unreadable"


def test_a_frame_that_is_not_there(client: TestClient) -> None:
    assert send(client, "nobody", works(client)[0]["id"]).status_code == 404
    assert client.get("/api/sender", params={"frame": "nobody"}).status_code == 404


def test_what_is_on_the_tv_survives_a_rename_of_the_file(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """The artwork gets another ID then, and is still the one on the Frame."""
    frame_id = connect(client, living_room)
    work = next(one for one in works(client) if one["title"] == "Blue Ray")
    send(client, frame_id, work["id"])
    file = settings.art_root / work["relative_path"]
    file.rename(file.with_name("Renamed.png"))
    client.post("/api/rescan")

    def shown() -> str:
        return frame_of(client, frame_id)["shows"]["filename"]

    wait_until(lambda: shown() == "Renamed.png", "the new name")
    assert send(client, frame_id, frame_of(client, frame_id)["shows"]["id"])
    assert len(living_room.uploads) == 1


def test_the_picture_fills_the_screen_without_losing_any_of_it(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """Without a mat it is on black in the shape of the screen, and with one in its
    own shape."""
    Image.new("RGB", (300, 600), (200, 60, 40)).save(settings.art_root / "Tall.png")
    client.post("/api/rescan")
    wait_until(lambda: any(o["title"] == "Tall" for o in works(client)), "the work")
    work_id = next(o["id"] for o in works(client) if o["title"] == "Tall")
    frame_id = connect(client, living_room)

    send(client, frame_id, work_id)
    send(client, frame_id, work_id, "shadowbox_polar")

    bare, matted = (Image.open(BytesIO(one.data)) for one in living_room.uploads)
    assert bare.size == (3840, 2160)
    assert bare.getpixel((100, 1080)) == (0, 0, 0)
    assert bare.getpixel((1920, 5)) == pytest.approx((200, 60, 40), abs=4)
    assert matted.width / matted.height == pytest.approx(1 / 2, abs=0.01)
