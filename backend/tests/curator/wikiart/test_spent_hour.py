"""A work whose task cannot ask WikiArt, because its hour is spent: the task goes on
without it, and only a confirmed match is saved. Otherwise the work waits."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from artwall.core.codes import told
from support.curating import (
    LA_ROCHELLE,
    LA_ROCHELLE_PICTURE,
    curated,
    details,
    looking_at,
    saving,
    searching,
)
from support.evidence import evidence_of
from support.fake_source import Answer, Museum
from support.fake_wikiart import DETAILS, PORT, WikiArt, painting
from support.paintings import as_file, brushwork
from support.scripted_model import Script, Turn
from support.wikiart_requests import allow

SPENT = "WikiArt was asked as often as it allows in an hour."
WAITS = "This work waits until WikiArt can be asked again."
WORDS = "Signac La Rochelle"
IN_WIKIART: Turn = [("search_sources", {"where": "wikiart", "words": WORDS})]
BY_ARTIST: Turn = [("list_artist_works", {"where": "wikiart", "artist": "Paul Signac"})]
OWN, OTHER = 1, 2


@pytest.fixture
def art_root(art_root: Path) -> Path:
    """The art root, with a picture that can be recognized."""
    path = art_root / "By Artist" / "Signac" / "Paul Signac - La Rochelle.jpg"
    brushwork(OWN).save(path)
    return art_root


def museum_has(museum: Museum, picture: int) -> None:
    """Give the museum a work with the title and artist, and this picture."""
    museum.answers["/search"] = {"data": [LA_ROCHELLE]}
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(picture)))


def run(client: TestClient, scripts: list[Script], work: str, *turns: Turn) -> Script:
    script = Script(list(turns))
    scripts.append(script)
    client.put("/api/curator/log", json={"on": True})
    return script


def log(client: TestClient) -> dict[str, Any]:
    """Return the record of the latest task."""
    [task, *_] = client.get("/api/curator/log").json()["tasks"]
    found: dict[str, Any] = client.get(f"/api/curator/log/{task['id']}").json()
    return found


def test_known_before_it_starts_the_model_hears_nothing_of_wikiart(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    allow(client, 1)
    script = run(client, scripts, signac, searching(WORDS), saving())

    assert curated(client, signac) == {"result": "waits", "message": WAITS}

    heard = f"{script.instructions}{script.parameters}{script.requests}"
    assert "wikiart" not in heard.lower()
    assert "not_searched" not in evidence_of(script)
    assert wikiart.asked == ["login"]
    # The user does.
    who = [entry["who"] for entry in log(client)["entries"]]
    assert f"Goes on without WikiArt: {SPENT}" in who
    assert who[-2:] == [
        (
            "Saved nothing yet: “Paul Signac La Rochelle” waits until WikiArt can be"
            " asked again"
        ),
        "Artwall stopped the task",
    ]
    assert log(client)["result"] == "Waits until WikiArt can be asked again"


def test_a_match_that_artwall_confirmed_is_saved_at_once(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    allow(client, 1)
    museum_has(museum, OWN)
    run(
        client,
        scripts,
        signac,
        searching(WORDS),
        saving(verdict="the same work", result=0),
    )

    assert curated(client, signac)["result"] == "curated"

    work = details(client, signac)
    assert (work["year"], work["match_not_confirmed"]) == (1912, False)
    assert told("goes-on-without-wikiart") in work["curator_steps"]


def test_a_match_that_is_not_confirmed_waits(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    allow(client, 1)
    museum_has(museum, OTHER)
    before = details(client, signac)
    turns = (
        searching(WORDS),
        looking_at(signac),
        saving(verdict="the same work", result=0),
    )
    run(client, scripts, signac, *turns)
    assert curated(client, signac)["result"] == "waits"
    assert details(client, signac) == before

    # Once WikiArt can be asked, it is saved whatever it is.
    allow(client, 400)
    run(client, scripts, signac, *turns)
    assert curated(client, signac)["result"] == "curated"
    assert details(client, signac)["match_not_confirmed"] is True


def test_when_it_turns_out_later_the_model_hears_once_to_go_on(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    wikiart.limit_reached = True
    script = run(
        client, scripts, signac, searching(WORDS), IN_WIKIART, BY_ARTIST, saving()
    )

    assert curated(client, signac)["result"] == "waits"

    problem = {"problem": f"{SPENT} Go on without it."}
    assert script.answers[1:3] == [problem, problem]
    # It is not offered any more, and WikiArt was asked only once.
    properties = script.parameters["search_sources"]["properties"]
    assert "where" not in properties
    assert wikiart.asked == ["login", "PaintingSearch"]
    who = [entry["who"] for entry in log(client)["entries"]]
    assert f"Could not search WikiArt: {SPENT}" in who


def test_an_hour_that_ends_after_a_first_answer_makes_it_wait_too(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """WikiArt was asked, but not for all that the Curator wanted."""
    allow(client, 2)
    wikiart.paintings = [painting(9, "Snow", "Paul Signac")]
    script = run(
        client, scripts, signac, searching(WORDS), IN_WIKIART, BY_ARTIST, saving()
    )

    assert curated(client, signac)["result"] == "waits"
    assert "sources" in script.answers[1]


def test_a_match_of_wikiart_that_lacks_its_details_waits(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """Also when its picture was recognized, and nothing more is asked of the model."""
    allow(client, 2)
    wikiart.pictures = {PORT["id"]: as_file(brushwork(OWN))}
    script = run(
        client,
        scripts,
        signac,
        searching(WORDS),
        IN_WIKIART,
        looking_at(signac),
        saving(verdict="the same work", result=0),
        saving(),
    )

    assert curated(client, signac)["result"] == "waits"

    assert found_same(script)
    assert len(script.requests) == 4
    assert wikiart.asked_for(DETAILS) == []


def found_same(script: Script) -> bool:
    [result] = script.answers[1]["sources"][0]["results"]
    return bool(result["same_picture"])


def test_a_task_that_stops_without_wikiart_waits_and_is_no_failed_try(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    allow(client, 1)
    run(client, scripts, signac, searching(WORDS))  # It ends without saving.
    assert curated(client, signac)["result"] == "waits"

    allow(client, 400)
    run(client, scripts, signac, searching(WORDS))
    assert curated(client, signac)["result"] == "failed"


def test_with_only_wikiart_the_model_is_not_asked_at_all(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    for source in client.get("/api/sources").json()["sources"]:
        if source["name"] == "Museum 1":
            off = {"enabled": False}
            client.put(f"/api/sources/{source['id']}/enabled", json=off)
    allow(client, 1)
    script = run(client, scripts, signac, saving())

    assert curated(client, signac)["result"] == "waits"

    assert script.requests == []


def test_what_needs_no_source_does_not_wait(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """Such as a style, for which the Curator never asks WikiArt."""
    allow(client, 1)
    run(client, scripts, signac, saving())
    only_style = chosen(["style"], again=False)
    assert curated(client, signac, only_style)["result"] != "waits"
    steps = details(client, signac)["curator_steps"]
    assert "wikiart" not in str(steps).lower()


def test_a_silent_wikiart_whose_hour_is_spent_when_it_is_asked_again(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """The save is not refused for it, and what others have is not lost."""
    wikiart.broken = {"/en/api/2/PaintingSearch"}

    def then_spent(script: Script) -> Any:
        wikiart.limit_reached = True
        turn = saving()
        assert callable(turn)
        return turn(script)

    script = run(client, scripts, signac, searching(WORDS), IN_WIKIART, then_spent)
    assert curated(client, signac)["result"] == "waits"
    assert len(script.requests) == 3
