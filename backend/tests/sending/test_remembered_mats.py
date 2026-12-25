"""API coverage for the mats that each Frame remembers, and what does not count."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.sending.frames.store import FrameStore
from support.client import wait_for_initial_scan
from support.fake_frame import FakeFrame
from support.frame_requests import checked_after_tidying, connect, frame_of, send
from support.starting_mats import (
    SHADOWBOX_POLAR,
    WIDE_NAVY,
    add_works,
    sender_of,
)

TWO_TALL = [("First.png", 300, 400, None), ("Second.png", 300, 400, None)]
RELEASED = Path(__file__).parents[1] / "settings" / "frames.json"


def test_each_frame_remembers_its_own_mat(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame, settings: Settings
) -> None:
    ids = add_works(client, settings, TWO_TALL)
    first, second = connect(client, living_room), connect(client, bedroom)

    send(client, first, ids["First"], "modernwide_navy")

    assert sender_of(client, first, ids["Second"])["start_mat"] == WIDE_NAVY
    assert sender_of(client, second, ids["First"])["start_mat"] == SHADOWBOX_POLAR
    assert sender_of(client, second)["remembered_mat"] is None


def test_a_mat_is_remembered_after_a_restart(
    living_room: FakeFrame, settings: Settings
) -> None:
    with TestClient(create_app(settings)) as client:
        wait_for_initial_scan(client)
        ids = add_works(client, settings, TWO_TALL)
        frame_id = connect(client, living_room)
        send(client, frame_id, ids["Second"])
        send(client, frame_id, ids["First"], "modernwide_navy")

    with TestClient(create_app(settings)) as again:
        wait_for_initial_scan(again)
        assert sender_of(again, frame_id)["remembered_mat"] == WIDE_NAVY
        assert sender_of(again, frame_id, ids["Second"])["start_mat"] is None


def test_a_file_from_before_mats_were_remembered_is_read_whole(tmp_path: Path) -> None:
    """What a work has on the Frame counts from the start, and the rest stays."""
    shutil.copy(RELEASED, tmp_path / "frames.json")

    (frame,) = FrameStore(tmp_path).get().frames

    assert frame.last_mat is None
    assert (frame.token, frame.keep) == ("tv-token", 12)
    (work,) = frame.sent
    assert (work.mat, work.mat_counts) == ("modern_polar", True)


def test_a_work_that_fits_starts_bare_but_its_mat_counts(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    fits = ("Fits.png", 1920, 1080, None)
    ids = add_works(client, settings, [*TWO_TALL, fits])
    frame_id = connect(client, living_room)

    send(client, frame_id, ids["Fits"], "modernwide_navy")

    told = sender_of(client, frame_id, ids["Fits"])
    assert (told["start_mat"], told["remembered_mat"]) == (None, WIDE_NAVY)
    assert sender_of(client, frame_id, ids["First"])["start_mat"] == WIDE_NAVY


def test_a_picture_that_is_no_artwork_yet_starts_as_one_that_does_not_fit(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    ids = add_works(client, settings, TWO_TALL)
    assert sender_of(client)["start_mat"] == SHADOWBOX_POLAR
    frame_id = connect(client, living_room)
    assert sender_of(client, frame_id)["start_mat"] == SHADOWBOX_POLAR

    send(client, frame_id, ids["First"], "modernwide_navy")

    assert sender_of(client, frame_id)["start_mat"] == WIDE_NAVY


def test_a_work_that_is_gone_from_the_frame_starts_with_the_last_mat(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    ids = add_works(client, settings, TWO_TALL)
    frame_id = connect(client, living_room)
    send(client, frame_id, ids["First"], "shadowbox_black")
    send(client, frame_id, ids["Second"], "modernwide_navy")
    start = sender_of(client, frame_id, ids["First"])["start_mat"]
    assert start == {"type": "shadowbox", "color": "black"}

    del living_room.pictures[living_room.uploads[0].content_id]
    checked_after_tidying(client, living_room, frame_id)

    assert sender_of(client, frame_id, ids["First"])["start_mat"] == WIDE_NAVY


@pytest.mark.parametrize("shows", ["refuses", "ignores"])
def test_a_send_that_is_not_shown_does_not_count(
    client: TestClient, living_room: FakeFrame, settings: Settings, shows: str
) -> None:
    """Also not for that work, although the TV has the picture. Sent again, it does."""
    ids = add_works(client, settings, TWO_TALL)
    frame_id = connect(client, living_room)
    living_room.refuses = {"select_image"} if shows == "refuses" else set()
    living_room.ignores_showing = shows == "ignores"

    failed = send(client, frame_id, ids["First"], "modernwide_navy")

    assert failed.status_code == 502
    assert len(living_room.uploads) == 1
    for title in ("First", "Second"):
        told = sender_of(client, frame_id, ids[title])
        assert told["start_mat"] == SHADOWBOX_POLAR
        assert told["remembered_mat"] is None

    living_room.refuses, living_room.ignores_showing = set(), False
    assert send(client, frame_id, ids["First"], "modernwide_navy").status_code == 200
    assert len(living_room.uploads) == 1
    assert sender_of(client, frame_id, ids["First"])["start_mat"] == WIDE_NAVY


def test_a_work_on_trial_has_its_mat_and_does_not_count(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    # So that the only work there is to show is a tall one.
    for path in settings.art_root.rglob("*"):
        if path.is_file():
            path.unlink()
    ids = add_works(client, settings, TWO_TALL[:1])
    frame_id = connect(client, living_room)

    shown = client.put(f"/api/frames/{frame_id}/trial")

    assert shown.is_success, shown.text
    assert living_room.uploads[0].mat == "shadowbox_polar"
    trial = frame_of(client, frame_id)["shows"]["id"]
    assert trial == ids["First"]
    assert sender_of(client, frame_id)["remembered_mat"] is None

    ids = add_works(client, settings, TWO_TALL)
    send(client, frame_id, ids["Second"], "modernwide_navy")
    assert sender_of(client, frame_id, trial)["start_mat"] == WIDE_NAVY
