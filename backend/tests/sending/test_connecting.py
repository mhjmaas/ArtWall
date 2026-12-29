"""API coverage for connecting a Frame, against simulated TVs over real sockets."""

from __future__ import annotations

import logging
import stat
import threading

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.core.config import Settings
from support.fake_frame import FakeFrame, running
from support.frame_requests import (
    checked,
    connect,
    frame_of,
    household,
    problem_of,
    send,
    wait_until,
    works,
)
from support.told_codes import refused_fields


def look(client: TestClient, address: str):
    return client.post("/api/frames/look", json={"address": address})


def test_looking_finds_the_tv_without_asking_on_it(
    client: TestClient, living_room: FakeFrame
) -> None:
    found = look(client, f" {living_room.address} ")

    assert found.json() == {
        "outcome": "new",
        "name": '50" The Frame',
        "model": "QE50LS03FAUXXN",
    }
    assert living_room.questions == 0
    assert household(client)["frames"] == []


def test_a_frame_without_a_token_counts_as_connected(
    client: TestClient, living_room: FakeFrame, settings: Settings
) -> None:
    """It is connected when its art connection works, whatever it gives."""
    frame_id = connect(client, living_room)

    frame = frame_of(client, frame_id)
    assert frame["name"] == '50" The Frame'
    assert frame["model"] == "QE50LS03FAUXXN"
    assert frame["address"] == living_room.address
    assert (frame["state"], frame["favorite"]) == ("connected", True)
    assert (frame["works"], frame["shows"], frame["keep"]) == (0, None, 20)
    assert living_room.questions == 1
    file = settings.data_dir / "frames.json"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600


def test_a_token_is_kept_replaced_and_never_told(
    client: TestClient, bedroom: FakeFrame, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        frame_id = connect(client, bedroom)
        bedroom.token = "newer-token"
        checked(client, frame_id)
        checked(client, frame_id)

    assert bedroom.tokens[0] is None
    assert bedroom.tokens[-1] == "newer-token"
    assert "secret-token" in bedroom.tokens
    told = client.get("/api/frames").text
    assert "token" not in told
    # The TV's own log has them.
    logged = " ".join(
        one.getMessage() for one in caplog.records if one.name != "websockets.server"
    )
    assert "Frame at" in logged
    assert "secret-token" not in logged and "newer-token" not in logged


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"is_frame": False}, "tv-is-no-frame"),
        ({"power": "standby"}, "frame-asleep"),
    ],
)
def test_a_tv_that_cannot_be_connected_says_why(
    client: TestClient, living_room: FakeFrame, changes: dict[str, object], code: str
) -> None:
    for name, value in changes.items():
        setattr(living_room, name, value)

    assert problem_of(look(client, living_room.address)) == code
    address = {"address": living_room.address}
    assert problem_of(client.post("/api/frames", json=address)) == code
    assert living_room.questions == 0


def test_an_address_where_nothing_answers(client: TestClient) -> None:
    assert problem_of(look(client, "127.0.0.1:9")) == "nothing-at-address"


@pytest.mark.parametrize("address", ["", "192.168.1.50/x?y", "a b", "tv:99999", "@"])
def test_what_is_no_address_is_refused(client: TestClient, address: str) -> None:
    response = look(client, address)

    assert refused_fields(response) == {"address": told("tv-address-not-accepted")}


def test_a_tv_that_is_connected_already_says_which_frame_it_is(
    client: TestClient, living_room: FakeFrame
) -> None:
    connect(client, living_room, "Living Room Frame")

    # Also while it is in standby.
    living_room.power = "standby"
    again = look(client, living_room.address)

    assert again.json()["detail"] == told(
        "tv-connected-already", frame="Living Room Frame"
    )


@pytest.mark.parametrize(
    ("answer", "code"),
    [("deny", "connecting-denied"), ("ignore", "connecting-unanswered")],
)
def test_after_a_refusal_or_no_answer_it_can_be_asked_again(
    client: TestClient, living_room: FakeFrame, answer: str, code: str
) -> None:
    living_room.answer = answer
    address = {"address": living_room.address}
    assert problem_of(client.post("/api/frames", json=address)) == code
    assert household(client)["frames"] == []

    living_room.answer = "allow"
    connect(client, living_room)
    assert living_room.questions == 2


def test_waiting_for_the_remote_can_be_stopped(
    client: TestClient, living_room: FakeFrame
) -> None:
    living_room.answer = "wait"
    address = {"address": living_room.address}
    answers = []
    asking = threading.Thread(
        target=lambda: answers.append(client.post("/api/frames", json=address))
    )
    asking.start()
    wait_until(lambda: living_room.questions == 1, "the question on the TV")

    assert client.post("/api/frames/stop", json=address).status_code == 200

    asking.join(5)
    assert problem_of(answers[0]) == "connecting-stopped"
    living_room.gate.set()
    assert household(client)["frames"] == []


def test_stopping_also_works_while_artwall_still_looks(
    client: TestClient, living_room: FakeFrame
) -> None:
    living_room.look_gate = threading.Event()
    address = {"address": living_room.address}
    answers = []
    asking = threading.Thread(
        target=lambda: answers.append(client.post("/api/frames", json=address))
    )
    asking.start()
    wait_until(lambda: living_room.looks == 1, "the look")

    client.post("/api/frames/stop", json=address)
    living_room.look_gate.set()

    asking.join(5)
    assert problem_of(answers[0]) == "connecting-stopped"
    assert living_room.questions == 0


def test_a_token_in_an_error_does_not_reach_the_log(
    client: TestClient, bedroom: FakeFrame, caplog: pytest.LogCaptureFixture
) -> None:
    """The library that connects tells the whole address when the TV turns it down."""
    frame_id = connect(client, bedroom)
    bedroom.shut = True

    with caplog.at_level(logging.DEBUG, logger="artwall"):
        assert checked(client, frame_id)["state"] == "silent"
        send(client, frame_id, works(client)[0]["id"])

    logged = [one for one in caplog.records if one.name.startswith("artwall")]
    assert logged
    assert "secret-token" not in " ".join(one.getMessage() for one in logged)


def test_the_users_check_is_not_lost_to_one_that_goes_on(
    client: TestClient, living_room: FakeFrame
) -> None:
    """The Frame moved while the check of every minute waits at its old address."""
    frame_id = connect(client, living_room)
    living_room.look_gate = threading.Event()
    looks = living_room.looks
    with running(FakeFrame(accepted={"Artwall"})) as moved:
        waiting = threading.Thread(target=lambda: checked(client, frame_id))
        waiting.start()
        wait_until(lambda: living_room.looks > looks, "the check")
        living_room.device_id = "uuid:neighbors"

        answers = []
        address = {"address": moved.address}
        url = f"/api/frames/{frame_id}/address"
        moving = threading.Thread(
            target=lambda: answers.append(client.put(url, json=address))
        )
        moving.start()
        wait_until(lambda: moved.looks > 0, "the look at the new address")
        living_room.look_gate.set()
        moving.join(5)
        waiting.join(5)

        assert answers[0].json()["frames"][0]["state"] == "connected"


def test_a_question_that_comes_back_leads_to_connecting_again(
    client: TestClient, living_room: FakeFrame
) -> None:
    """The TV may ask again instead of refusing, and nobody may answer."""
    frame_id = connect(client, living_room)
    living_room.accepted.clear()
    living_room.answer = "wait"

    assert checked(client, frame_id)["state"] == "forgotten"
    sent = send(client, frame_id, works(client)[0]["id"])
    assert problem_of(sent) == "frame-forgot-artwall"


def test_names_are_the_users_own_and_all_different(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame
) -> None:
    bedroom.name = living_room.name
    first, second = connect(client, living_room), connect(client, bedroom)
    assert frame_of(client, second)["name"] == '50" The Frame 2'

    def rename(name: str):
        return client.put(f"/api/frames/{first}/name", json={"name": name})

    assert rename("  Living   Room Frame ").status_code == 200
    assert frame_of(client, first)["name"] == "Living Room Frame"
    for name, problem in {
        "": told("frame-name-missing"),
        "   ": told("frame-name-missing"),
        "x" * 61: told("frame-name-too-long", most=60),
        '50" the frame 2': told("frame-name-taken"),
    }.items():
        assert refused_fields(rename(name)) == {"name": problem}
    assert frame_of(client, first)["name"] == "Living Room Frame"


def test_the_same_tv_at_a_new_address_stays_the_same_frame(
    client: TestClient, living_room: FakeFrame
) -> None:
    frame_id = connect(client, living_room, "Living Room Frame")
    with running(FakeFrame(accepted={"Artwall"})) as moved:
        response = client.put(
            f"/api/frames/{frame_id}/address", json={"address": moved.address}
        )

        assert response.status_code == 200, response.text
        assert response.json()["found"]["outcome"] == "same"
        (frame,) = response.json()["frames"]
        assert frame["address"] == moved.address
        assert (frame["name"], frame["state"]) == ("Living Room Frame", "connected")
        assert moved.questions == 0


def test_another_tv_at_an_address_has_to_be_connected_first(
    client: TestClient, living_room: FakeFrame, bedroom: FakeFrame
) -> None:
    frame_id = connect(client, living_room, "Living Room Frame")
    url = f"/api/frames/{frame_id}/address"

    other = client.put(url, json={"address": bedroom.address})

    assert other.json()["found"]["outcome"] == "new"
    assert frame_of(client, frame_id)["address"] == living_room.address
    assert bedroom.questions == 0
    assert (
        problem_of(client.put(url, json={"address": "127.0.0.1:9"}))
        == "nothing-at-address"
    )
    connect(client, bedroom, "Bedroom Frame")
    twice = client.put(url, json={"address": bedroom.address})
    assert problem_of(twice) == "tv-connected-already"


def test_a_frame_that_forgot_artwall_is_asked_only_by_the_user(
    client: TestClient, living_room: FakeFrame
) -> None:
    """Otherwise the question would come back with every check."""
    frame_id = connect(client, living_room)
    living_room.accepted.clear()
    living_room.answer = "deny"
    assert checked(client, frame_id)["state"] == "forgotten"
    asked = living_room.questions
    assert checked(client, frame_id)["state"] == "forgotten"
    assert living_room.questions == asked

    living_room.answer = "allow"
    again = client.post(f"/api/frames/{frame_id}/connect")

    assert again.status_code == 200, again.text
    assert frame_of(client, frame_id)["state"] == "connected"


def test_a_frame_that_does_not_answer_or_sleeps_says_so(
    client: TestClient, living_room: FakeFrame
) -> None:
    with running(FakeFrame(device_id="uuid:hallway")) as hallway:
        frame_id = connect(client, hallway)
        hallway.power = "standby"
        assert checked(client, frame_id)["state"] == "asleep"
        hallway.power = "on"
        assert checked(client, frame_id)["state"] == "connected"
    assert checked(client, frame_id)["state"] == "silent"


def test_a_file_with_the_frames_that_cannot_be_read_is_told(
    client: TestClient, settings: Settings
) -> None:
    (settings.data_dir / "frames.json").write_text("{", encoding="utf-8")

    unreadable = client.get("/api/frames")

    assert unreadable.status_code == 500
    assert unreadable.json()["detail"] == told("frames-unreadable", file="frames.json")
