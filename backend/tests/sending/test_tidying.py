"""API coverage for the works that stay on a simulated Frame, and those that go."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import wait_for_initial_scan
from support.fake_frame import ART_STORE_PICTURE, OWN_PICTURE, FakeFrame, running
from support.files import hang_pictures
from support.frame_requests import (
    checked,
    checked_after_tidying,
    connect,
    frame_of,
    problem_of,
    send,
    wait_until,
    works,
)


@pytest.fixture
def art_root(art_root: Path) -> Path:
    hang_pictures(art_root, 9)
    return art_root


@pytest.fixture
def frame_id(client: TestClient, living_room: FakeFrame) -> Iterator[str]:
    """A Frame on which the latest five works stay."""
    frame_id = connect(client, living_room, "Living Room Frame")
    kept = client.put(f"/api/frames/{frame_id}/keep", json={"keep": 5})
    assert kept.status_code == 200, kept.text
    yield frame_id


def send_works(client: TestClient, frame_id: str, count: int) -> None:
    """Send this many different works."""
    many = [one for one in works(client) if one["folder"] == "Many"]
    for work in many[:count]:
        assert send(client, frame_id, work["id"]).status_code == 200


def test_the_latest_works_stay_and_nothing_else_is_deleted(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    send_works(client, frame_id, 8)

    names = [one.content_id for one in living_room.uploads]
    wait_until(lambda: living_room.sent == names[3:], "only the latest five")
    assert {OWN_PICTURE, ART_STORE_PICTURE} <= living_room.pictures.keys()
    wait_until(lambda: frame_of(client, frame_id)["works"] == 5, "their count")


def test_favorites_on_the_tv_and_what_it_shows_stay(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    client.put(f"/api/frames/{frame_id}/keep", json={"keep": None})
    send_works(client, frame_id, 8)
    names = [one.content_id for one in living_room.uploads]
    living_room.make_favorite(names[0])
    living_room.current = names[1]

    client.put(f"/api/frames/{frame_id}/keep", json={"keep": 5})

    kept = [names[0], names[1], *names[3:]]
    wait_until(lambda: living_room.sent == kept, "the third work to go")
    assert living_room.deleted == [names[2]]


def test_another_picture_with_the_id_of_a_sent_one_stays(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    """As after a reset of the TV, which then counts from the start again."""
    send_works(client, frame_id, 1)
    checked_after_tidying(client, living_room, frame_id)
    content_id = living_room.uploads[0].content_id
    living_room.pictures[content_id]["image_date"] = "2025:05:05 05:05:05"

    assert checked(client, frame_id)["works"] == 0
    assert frame_of(client, frame_id)["shows"] is None
    removed = client.delete(f"/api/frames/{frame_id}", params={"with_works": True})

    assert removed.status_code == 200, removed.text
    assert living_room.deleted == []


def test_the_record_survives_a_new_server_and_a_new_catalog(
    client: TestClient, living_room: FakeFrame, frame_id: str, settings: Settings
) -> None:
    send_works(client, frame_id, 2)
    checked_after_tidying(client, living_room, frame_id)
    for file in settings.data_dir.glob("catalog*"):
        file.unlink()

    with TestClient(create_app(settings)) as later:
        wait_for_initial_scan(later)
        frame = checked(later, frame_id)
        assert (frame["name"], frame["works"]) == ("Living Room Frame", 2)
        assert frame["shows"]["folder"] == "Many"
        send_works(later, frame_id, 2)
    assert len(living_room.uploads) == 2


@pytest.mark.parametrize("with_works", [True, False])
def test_removing_a_frame_deletes_its_works_only_when_asked(
    client: TestClient, living_room: FakeFrame, frame_id: str, with_works: bool
) -> None:
    send_works(client, frame_id, 3)
    first, second, on_screen = (one.content_id for one in living_room.uploads)
    assert frame_of(client, frame_id)["works"] == 3

    removed = client.delete(
        f"/api/frames/{frame_id}", params={"with_works": with_works}
    )

    assert removed.json()["frames"] == []
    left = [on_screen] if with_works else [first, second, on_screen]
    assert living_room.sent == left
    assert OWN_PICTURE in living_room.pictures


def test_only_the_works_that_can_go_are_offered_for_deleting(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    """Not the favorites on the TV, nor what it goes back to in art mode."""
    send_works(client, frame_id, 4)
    living_room.make_favorite(living_room.sent[0])
    living_room.art_mode = False

    frame = checked_after_tidying(client, living_room, frame_id)

    assert (frame["works"], frame["deletable"], frame["shows"]) == (4, 2, None)


def test_a_frame_that_does_not_delete_stays_with_its_record(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    send_works(client, frame_id, 3)
    living_room.keeps_everything = True

    url = f"/api/frames/{frame_id}"
    refused = client.delete(url, params={"with_works": True})

    assert problem_of(refused) == "works-not-deleted"
    assert frame_of(client, frame_id)["works"] == 3


def test_nothing_is_deleted_while_it_is_not_known_what_the_tv_shows(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    client.put(f"/api/frames/{frame_id}/keep", json={"keep": None})
    send_works(client, frame_id, 8)
    living_room.refuses = {"get_current_artwork"}

    client.put(f"/api/frames/{frame_id}/keep", json={"keep": 5})

    checked_after_tidying(client, living_room, frame_id)
    assert living_room.deleted == []


def test_checking_with_a_work_costs_no_other_work(
    client: TestClient, living_room: FakeFrame, frame_id: str
) -> None:
    """What was there comes back, although it is the oldest one."""
    send_works(client, frame_id, 5)
    oldest = living_room.sent[0]
    living_room.current = oldest

    client.put(f"/api/frames/{frame_id}/trial")
    client.put(f"/api/frames/{frame_id}/keep", json={"keep": 5})
    checked_after_tidying(client, living_room, frame_id)
    client.delete(f"/api/frames/{frame_id}/trial")

    assert living_room.current == oldest
    assert len(living_room.sent) == 5


def test_a_frame_that_cannot_be_reached_keeps_its_works(client: TestClient) -> None:
    with running(FakeFrame(mac=None)) as tv:
        frame_id = connect(client, tv)
        send_works(client, frame_id, 1)
    url = f"/api/frames/{frame_id}"

    assert problem_of(client.delete(url, params={"with_works": True})) == "frame-silent"
    assert frame_of(client, frame_id)["works"] == 1
    assert client.delete(url).json()["frames"] == []
