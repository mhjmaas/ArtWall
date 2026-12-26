"""API coverage for what a work starts with when it is sent to a Frame."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.fake_frame import FakeFrame
from support.frame_requests import connect, send
from support.starting_mats import add_work, add_works, sender_of


def test_a_tall_work_starts_with_shadowbox_polar_on_a_new_frame(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A tall work that does not fit 16:9 starts with Shadowbox in Polar."""
    work_id = add_work(client, settings, "Tall.png", 300, 400)
    frame_id = connect(client, living_room)

    sender = sender_of(client, frame_id, work_id)

    assert sender["start_mat"] == {"type": "shadowbox", "color": "polar"}
    assert sender["mats_status"] == "listed"


def test_a_16_9_work_starts_without_a_mat(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A work that fits 16:9 starts without a mat, each time."""
    work_id = add_work(client, settings, "Wide.png", 1920, 1080)
    frame_id = connect(client, living_room)

    sender = sender_of(client, frame_id, work_id)

    assert sender["start_mat"] is None


def test_a_work_that_loses_at_most_2_percent_fits(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """1920x1088 loses 0.7% and fits; 1920x1200 (16:10) loses 10% and does not."""
    ids = add_works(
        client,
        settings,
        [("Fits.png", 1920, 1088, None), ("NoFit.png", 1920, 1200, None)],
    )
    frame_id = connect(client, living_room)

    fits = sender_of(client, frame_id, ids["Fits"])
    no_fit = sender_of(client, frame_id, ids["NoFit"])

    assert fits["start_mat"] is None
    assert no_fit["start_mat"] == {"type": "shadowbox", "color": "polar"}


def test_a_photo_stored_on_its_side_counts_by_the_shape_that_is_seen(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A photo stored on its side (orientation 6) counts as it is seen.

    Stored as 1080x1920 (9:16 portrait), but orientation 6 swaps it to
    1920x1080 (16:9 landscape) as seen. A 16:9 work fits, so it starts without
    a mat.
    """
    work_id = add_work(client, settings, "Sideways.png", 1080, 1920, orientation=6)
    frame_id = connect(client, living_room)

    sender = sender_of(client, frame_id, work_id)

    assert sender["start_mat"] is None


def test_the_last_mat_sent_to_a_frame_is_remembered(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """After a send with another mat, the next work that does not fit starts
    with that one."""
    ids = add_works(
        client,
        settings,
        [("Tall.png", 300, 400, None), ("Other.png", 300, 400, None)],
    )
    frame_id = connect(client, living_room)

    # Send the first work with a Wide mat in Navy.
    send(client, frame_id, ids["Tall"], "modernwide_navy")

    # The next work that does not fit starts with that same mat.
    sender = sender_of(client, frame_id, ids["Other"])
    assert sender["start_mat"] == {"type": "modernwide", "color": "navy"}


def test_a_work_starts_with_the_mat_it_has_on_the_frame(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """The same work starts with the mat of its latest send there, even when
    another mat was sent there since."""
    ids = add_works(
        client,
        settings,
        [("Tall.png", 300, 400, None), ("Other.png", 300, 400, None)],
    )
    frame_id = connect(client, living_room)

    # Send the tall work with Shadowbox in Polar, then another work with Wide Navy.
    send(client, frame_id, ids["Tall"], "shadowbox_polar")
    send(client, frame_id, ids["Other"], "modernwide_navy")

    # The tall work starts with the mat it has on the Frame (Shadowbox Polar),
    # not the last mat sent to the Frame (Wide Navy).
    sender = sender_of(client, frame_id, ids["Tall"])
    assert sender["start_mat"] == {"type": "shadowbox", "color": "polar"}


def test_sending_without_a_mat_does_not_wipe_the_last_mat(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """Sending with 'None' does not change the remembered last mat."""
    ids = add_works(
        client,
        settings,
        [
            ("Tall.png", 300, 400, None),
            ("Other.png", 300, 400, None),
            ("Third.png", 300, 400, None),
        ],
    )
    frame_id = connect(client, living_room)

    # Send Tall with Wide Navy, then Other without a mat.
    send(client, frame_id, ids["Tall"], "modernwide_navy")
    send(client, frame_id, ids["Other"])

    # A third work starts with Wide Navy, not Shadowbox Polar.
    sender = sender_of(client, frame_id, ids["Third"])
    assert sender["start_mat"] == {"type": "modernwide", "color": "navy"}


def test_a_work_sent_without_a_mat_starts_with_none(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A work sent with 'None' starts with 'None', and other works do not."""
    ids = add_works(
        client,
        settings,
        [("Tall.png", 300, 400, None), ("Other.png", 300, 400, None)],
    )
    frame_id = connect(client, living_room)

    # Send the tall work without a mat, then another work with a mat.
    send(client, frame_id, ids["Tall"])
    send(client, frame_id, ids["Other"], "modernwide_navy")

    # The tall work starts with None (it was sent without a mat).
    sender = sender_of(client, frame_id, ids["Tall"])
    assert sender["start_mat"] is None

    # Another work starts with the last mat sent to the Frame.
    sender = sender_of(client, frame_id, ids["Other"])
    assert sender["start_mat"] == {"type": "modernwide", "color": "navy"}


def test_practice_send_does_not_change_the_remembered_mat(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A practice send (no Frame) does not count as the last mat."""
    work_id = add_work(client, settings, "Tall.png", 300, 400)
    frame_id = connect(client, living_room)

    # Practice send with a mat (no frame).
    response = client.post(
        f"/api/art/{work_id}/send",
        json={"frame": None, "mat": {"type": "modernwide", "color": "navy"}},
    )
    assert response.status_code == 200

    # The frame still starts with Shadowbox in Polar (the fallback), not Wide Navy.
    sender = sender_of(client, frame_id, work_id)
    assert sender["start_mat"] == {"type": "shadowbox", "color": "polar"}


def test_a_tv_without_mats_starts_on_black(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A TV that lists no mats: the work starts on black, and can be sent."""
    living_room.mats = False
    work_id = add_work(client, settings, "Tall.png", 300, 400)
    frame_id = connect(client, living_room)

    sender = sender_of(client, frame_id, work_id)

    assert sender["mats_status"] == "none"
    assert sender["start_mat"] is None
    assert sender["mat_types"] == []
    assert sender["mat_colors"] == []

    # The work can still be sent on black.
    assert send(client, frame_id, work_id).status_code == 200


def test_a_failed_send_does_not_change_the_remembered_mat(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """A send that fails does not count as the last mat."""
    ids = add_works(
        client,
        settings,
        [("Tall.png", 300, 400, None), ("Other.png", 300, 400, None)],
    )
    frame_id = connect(client, living_room)

    # A send that fails (the TV refuses).
    living_room.refuses = {"send_image"}
    assert send(client, frame_id, ids["Tall"], "modernwide_navy").status_code == 502
    living_room.refuses = set()

    # The frame still starts with Shadowbox in Polar, not Wide Navy.
    sender = sender_of(client, frame_id, ids["Other"])
    assert sender["start_mat"] == {"type": "shadowbox", "color": "polar"}


def test_sample_with_a_work_that_fits_starts_without_a_mat(
    client: TestClient, settings: Settings
) -> None:
    """Without a Frame, a work that fits 16:9 starts without a mat."""
    work_id = add_work(client, settings, "Wide.png", 1920, 1080)

    response = client.get("/api/sender", params={"artwork": work_id})
    assert response.status_code == 200, response.text
    sender = response.json()

    assert sender["practice"] is True
    assert sender["start_mat"] is None


def test_sample_with_a_work_that_does_not_fit_starts_with_shadowbox(
    client: TestClient, settings: Settings
) -> None:
    """Without a Frame, a work that does not fit 16:9 starts with Shadowbox in
    Polar."""
    work_id = add_work(client, settings, "Tall.png", 300, 400)

    response = client.get("/api/sender", params={"artwork": work_id})
    assert response.status_code == 200, response.text
    sender = response.json()

    assert sender["practice"] is True
    assert sender["start_mat"] == {"type": "shadowbox", "color": "polar"}
