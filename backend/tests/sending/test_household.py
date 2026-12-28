"""API coverage for several Frames, the favorite, and checking one with a work."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.fake_frame import ART_STORE_PICTURE, OWN_PICTURE, FakeFrame, running
from support.frame_requests import (
    connect,
    frame_of,
    household,
    problem_of,
    send,
    works,
)


def favorite(client: TestClient) -> str:
    """Return the ID of the favorite, of which there is exactly one."""
    (one,) = [frame for frame in household(client)["frames"] if frame["favorite"]]
    frame_id: str = one["id"]
    return frame_id


def test_the_first_frame_is_the_favorite_until_the_user_chooses(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame
) -> None:
    first, second = connect(client, living_room), connect(client, bedroom)
    assert favorite(client) == first

    chosen = client.put(f"/api/frames/{second}/favorite")

    assert chosen.status_code == 200
    assert favorite(client) == second
    assert [one["id"] for one in household(client)["frames"]] == [first, second]


def test_the_frame_that_was_sent_to_last_follows_a_removed_favorite(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame
) -> None:
    with running(FakeFrame(device_id="uuid:hallway", name="Hallway")) as hallway:
        first, second = connect(client, living_room), connect(client, bedroom)
        third = connect(client, hallway)
        client.put(f"/api/frames/{second}/trial")
        client.delete(f"/api/frames/{second}/trial")
        send(client, third, works(client)[0]["id"])
        # A work that only checks a Frame does not count.
        client.put(f"/api/frames/{second}/trial")
        assert household(client)["next_favorite"] == third

        client.delete(f"/api/frames/{first}")

        assert favorite(client) == third


def test_removing_another_frame_keeps_the_favorite(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame
) -> None:
    first, second = connect(client, living_room), connect(client, bedroom)

    client.delete(f"/api/frames/{second}")

    assert favorite(client) == first
    client.delete(f"/api/frames/{first}")
    assert household(client)["frames"] == []
    connect(client, bedroom)
    assert favorite(client)


def test_a_work_checks_the_frame_and_leaves_nothing_behind(
    client: TestClient, living_room: FakeFrame
) -> None:
    """The Art Store's picture only comes back with another form of the request."""
    living_room.refused_categories = {"MY-C0008"}
    frame_id = connect(client, living_room)
    trial = f"/api/frames/{frame_id}/trial"

    assert client.put(trial).status_code == 200

    (sent,) = living_room.uploads
    assert (living_room.current, living_room.art_mode) == (sent.content_id, True)
    frame = frame_of(client, frame_id)
    assert frame["trying"] and frame["shows"]["title"]

    assert client.delete(trial).status_code == 200

    assert (living_room.current, living_room.art_mode) == (ART_STORE_PICTURE, False)
    assert living_room.deleted == [sent.content_id]
    frame = frame_of(client, frame_id)
    assert (frame["trying"], frame["shows"], frame["works"]) == (False, None, 0)


def test_taking_the_work_off_leaves_what_someone_else_chose(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room)
    client.put(f"/api/frames/{frame_id}/trial")
    living_room.current = OWN_PICTURE

    client.delete(f"/api/frames/{frame_id}/trial")

    assert (living_room.current, living_room.art_mode) == (OWN_PICTURE, True)
    assert living_room.sent == []


def test_a_work_that_was_on_the_tv_already_stays(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room)
    for work in works(client):
        send(client, frame_id, work["id"])
    count = len(living_room.uploads)

    client.put(f"/api/frames/{frame_id}/trial")
    client.delete(f"/api/frames/{frame_id}/trial")

    assert len(living_room.uploads) == count
    assert living_room.deleted == []


def test_the_check_with_a_work_tells_what_went_wrong(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room)
    living_room.refuses = {"send_image"}

    assert (
        problem_of(client.put(f"/api/frames/{frame_id}/trial")) == "frame-refused-work"
    )
    assert not frame_of(client, frame_id)["trying"]
