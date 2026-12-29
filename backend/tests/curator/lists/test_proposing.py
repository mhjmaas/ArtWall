"""Asking the Curator to propose the lists, following it, and stopping it."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.curator.lists.proposing import ListProposing
from artwall.curator.task import TaskLimits
from support.language_requests import speak
from support.proposing import (
    LOOK_AT_SIGNAC,
    confirmed,
    entry,
    finished,
    proposal,
    proposing,
    start,
    until,
    waiting,
    work,
)
from support.scripted_model import Script


def test_the_curator_proposes_the_lists_in_the_background(
    client: TestClient, scripts: list[Script]
) -> None:
    """Nothing changes until the user confirms; the proposal waits for them."""
    scripts.append(
        Script(
            turns=[
                LOOK_AT_SIGNAC,
                proposing(
                    styles=[entry("Pointillism", "From the folder By Artist/Signac")],
                    tags=[entry("harbour")],
                ),
            ]
        )
    )
    before = client.get("/api/lists").json()

    assert start(client)["running"] is True
    ended = finished(client)

    assert ended["ended"] == {
        "result": "proposal",
        "message": told("lists-ready"),
    }
    waiting = proposal(client)["proposal"]
    assert waiting["styles"] == [
        {
            "name": "Pointillism",
            "description": "Works of Pointillism.",
            "reason": "From the folder By Artist/Signac",
            "starter": False,
            "works": 0,
            "language": "en",
            "reason_language": "en",
            "first_name": "Pointillism",
        }
    ]
    assert waiting["tags"][0]["starter"] is True
    assert [step["told"] for step in ended["steps"]] == [
        told("works-found", works=2),
        told("lists-suggested", styles=1, tags=1, collections=0),
    ]
    assert "Impressionism" in [one["name"] for one in waiting["left_out"]["styles"]]
    assert (waiting["folders_seen"], waiting["folders"]) == (1, 2)
    assert client.get("/api/lists").json() == before


def test_only_one_proposal_is_made_at_a_time(
    client: TestClient, scripts: list[Script]
) -> None:
    scripts.append(Script(turns=[LOOK_AT_SIGNAC] * 50))
    start(client)

    again = client.post("/api/curator/lists")

    assert again.status_code == 409
    assert again.json()["detail"] == told("lists-suggested-already")
    client.post("/api/curator/lists/stop")


def test_without_a_model_nothing_is_proposed(client: TestClient) -> None:
    assert client.delete("/api/curator/model").status_code == 204

    response = client.post("/api/curator/lists")

    assert response.status_code == 409
    assert response.json()["detail"] == told("no-model")
    assert work(client)["running"] is False


def test_users_see_how_much_of_the_art_it_looked_at_and_its_latest_steps(
    client: TestClient, scripts: list[Script]
) -> None:
    script = Script(turns=[LOOK_AT_SIGNAC, proposing()], hold_before=1)
    scripts.append(script)
    start(client)

    status = until(client, lambda found: bool(found["steps"]))
    script.gate.set()

    assert status == {
        "running": True,
        "folders_seen": 1,
        "folders": 2,
        "works_seen": 2,
        "percent": 66,
        "steps": [{"told": told("works-found", works=2), "failed": False}],
        "ended": None,
    }
    finished(client)


def test_stop_ends_it_and_the_lists_stay_as_they_are(
    client: TestClient, scripts: list[Script]
) -> None:
    scripts.append(Script(turns=[LOOK_AT_SIGNAC, proposing()], hold_before=1))
    start(client)
    until(client, lambda found: bool(found["steps"]))

    response = client.post("/api/curator/lists/stop")

    assert response.status_code == 200
    assert response.json()["running"] is False
    assert response.json()["ended"] == {
        "result": "stopped",
        "message": told("lists-stopped"),
    }
    assert proposal(client)["proposal"] is None


def test_the_status_is_told_as_it_changes(client: TestClient) -> None:
    with client.stream("GET", "/api/curator/lists/events") as stream:
        lines = stream.iter_lines()
        assert next(lines) == "retry: 3000"
        assert next(lines) == ""
        first = next(lines)

    assert json.loads(first.removeprefix("data: ")) == work(client)


def with_limit(client: TestClient, requests: int) -> None:
    proposing_lists: ListProposing = client.app.state.proposing  # type: ignore[attr-defined]
    proposing_lists.limits = TaskLimits(requests=requests)


def test_at_a_limit_before_a_proposal_the_lists_stay_as_they_are(
    client: TestClient, scripts: list[Script]
) -> None:
    with_limit(client, 3)
    scripts.append(Script(turns=[LOOK_AT_SIGNAC] * 10))

    start(client)

    assert finished(client)["ended"] == {
        "result": "nothing",
        "message": told("lists-stopped-by-requests", requests=3),
    }
    assert proposal(client)["proposal"] is None


def test_at_a_limit_after_a_proposal_the_user_gets_what_it_has(
    client: TestClient, scripts: list[Script]
) -> None:
    """It had looked at most of the art, or the proposal had been refused."""
    with_limit(client, 4)
    scripts.append(
        Script(turns=[LOOK_AT_SIGNAC, proposing(tags=[entry("harbour")])] * 5)
    )

    start(client)

    assert finished(client)["ended"]["result"] == "proposal"
    assert [one["name"] for one in proposal(client)["proposal"]["tags"]] == ["harbour"]


def test_once_lists_were_confirmed_it_only_suggests_what_they_lack(
    client: TestClient, scripts: list[Script]
) -> None:
    """Nothing is removed, and nothing changes until the user adds a suggestion."""
    waiting(client, styles=["Pointillism"])
    confirmed(client, styles=["Pointillism"])
    before = client.get("/api/lists").json()
    scripts.append(
        Script(
            turns=[
                LOOK_AT_SIGNAC,
                proposing(
                    styles=[entry("pointillism"), entry("Tonalism")],
                    tags=[entry("evening", "Dusk in many folders")],
                ),
            ]
        )
    )

    start(client)

    assert finished(client)["ended"] == {
        "result": "suggestions",
        "message": told("lists-additions", entries=2),
    }
    found = proposal(client)
    assert found["proposal"] is None
    assert found["suggestions"] == {
        "styles": [
            {
                "name": "Tonalism",
                "description": "Works of Tonalism.",
                "reason": "From the folder Seascapes",
                "starter": False,
                "works": 0,
                "language": "en",
                "reason_language": "en",
                "first_name": "Tonalism",
            }
        ],
        "tags": [
            {
                "name": "evening",
                "description": "Works of evening.",
                "reason": "Dusk in many folders",
                "starter": True,
                "works": 0,
                "language": "en",
                "reason_language": "en",
                "first_name": "evening",
            }
        ],
        "collections": [],
    }
    assert client.get("/api/lists").json() == before


def test_the_starter_entries_in_it_are_in_the_language_of_the_lists(
    client: TestClient, scripts: list[Script]
) -> None:
    """Whichever name the Curator gives them. Using them brings all of their names."""
    client.delete("/api/lists/tags/unused").raise_for_status()
    speak(client, "nl")
    scripts.append(
        Script(
            turns=[
                LOOK_AT_SIGNAC,
                proposing(
                    tags=[
                        {**entry("harbour"), "what_belongs_here": ""},
                        entry("Haven"),
                        entry("landschap"),
                    ]
                ),
            ]
        )
    )
    start(client)
    finished(client)

    waiting = proposal(client)["proposal"]
    [haven, landscape] = waiting["tags"]
    assert (haven["name"], haven["starter"]) == ("haven", True)
    assert haven["description"] == "Schepen aan een kade, een haven of een havenstad."
    assert (landscape["name"], landscape["starter"]) == ("landschap", True)
    left_out = [one["name"] for one in waiting["left_out"]["tags"]]
    assert "avond" in left_out
    assert {"haven", "harbour", "evening"}.isdisjoint(left_out)

    confirmed(client, tags=[{key: haven[key] for key in ("name", "description")}])
    speak(client, "en")
    [harbour] = client.get("/api/lists").json()["tags"]
    assert harbour["name"] == "harbour"
    assert harbour["description"].startswith("Ships")
