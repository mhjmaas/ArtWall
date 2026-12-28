"""Works that need WikiArt once it was asked as often as it allows in an hour: they
wait in the queue, until it can be asked again."""

from __future__ import annotations

import time
from urllib.parse import quote

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.curating import (
    details,
    looking_at,
    saving,
    searching,
    start,
    statuses,
)
from support.curator_runs import artwork_id
from support.fake_wikiart import LOGIN, WikiArt
from support.queue_requests import ask, queue_status, queue_until
from support.scripted_model import Script, Turn
from support.wikiart_requests import allow


def needing_wikiart(*more: Turn) -> Script:
    """A model that finds nothing in the museum, and nothing in WikiArt if it hears of
    that."""
    return Script([searching("Signac La Rochelle"), *(more or [saving()])])


def test_a_work_waits_for_wikiart_with_nothing_saved(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    allow(client, 1)  # Checking the keys took it.
    before = details(client, signac)
    scripts.append(needing_wikiart())

    start(client, signac)
    status = queue_until(client, lambda one: one["wikiart"] is not None)

    assert status["wikiart"]["works"] == 1
    assert status["wikiart"]["per_hour"] == 1
    assert 3_000 < status["wikiart"]["again_at"] - time.time() <= 3_600
    assert status["state"] == "working"
    after = details(client, signac)
    assert after["curation_status"] == "waiting"
    unchanged = (
        "title",
        "artist",
        "year",
        "style",
        "curators_notes",
        "curator_steps",
        "origins",
    )
    assert [after[name] for name in unchanged] == [before[name] for name in unchanged]
    label = statuses(client)[signac]
    assert label["waiting"] is True
    assert label["ended"]["message"] == told("waits-for-wikiart")


def test_waiting_is_no_failed_try(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """A work gives up after three tries, but waits as often as it has to."""
    allow(client, 1)
    for _ in range(4):
        scripts.append(needing_wikiart())
        start(client, signac)
        queue_until(client, lambda one: not scripts and not one["busy"])
        assert queue_status(client)["wikiart"]["works"] == 1
    assert details(client, signac)["curation_status"] == "waiting"


def test_waiting_works_go_on_when_the_limit_is_raised(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    allow(client, 1)
    scripts.append(needing_wikiart())
    start(client, signac)
    queue_until(client, lambda one: one["wikiart"] is not None)

    done = needing_wikiart(
        [("search_sources", {"where": "wikiart", "words": "Signac La Rochelle"})],
        looking_at(signac),
        saving(verdict="the same work", result=0),
    )
    scripts.append(done)
    allow(client, 400)

    queue_until(client, lambda one: one["counts"]["waiting"] == 0)
    assert details(client, signac)["curation_status"] == "curated"


def test_waiting_works_go_on_when_wikiart_is_switched_off(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    allow(client, 1)
    scripts.append(needing_wikiart())
    start(client, signac)
    queue_until(client, lambda one: one["wikiart"] is not None)

    scripts.append(Script([searching("Signac"), saving()]))
    client.put("/api/sources/wikiart/enabled", json={"enabled": False})

    status = queue_until(client, lambda one: one["counts"]["waiting"] == 0)
    assert status["wikiart"] is None
    assert details(client, signac)["curation_status"] == "unable-to-match"


def test_a_waiting_work_that_a_user_checks_waits_no_more(
    client: TestClient, scripts: list[Script]
) -> None:
    allow(client, 1)
    welle = artwork_id(client, "Die Welle.jpg")
    scripts.append(needing_wikiart())
    start(client, welle)
    queue_until(client, lambda one: one["wikiart"] is not None)

    edited = client.patch(f"/api/art/{quote(welle, safe='')}", json={"title": "W"})
    assert edited.status_code == 200, edited.text

    queue_until(client, lambda one: one["wikiart"] is None)


def pass_time(client: TestClient, seconds: float) -> None:
    """Let the hour of WikiArt see a later time."""
    curator = client.app.state.curator  # type: ignore[attr-defined]
    curator.library.courtesy.hours._now = lambda: time.time() + seconds


def test_a_wikiart_that_cannot_be_reached_is_no_wikiart_that_answers_again(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    ask_it: Turn = [("search_sources", {"where": "wikiart", "words": "Signac"})]
    wikiart.limit_reached = True
    scripts.append(needing_wikiart(ask_it, saving()))
    start(client, signac)
    queue_until(client, lambda one: one["wikiart"] is not None)

    wikiart.limit_reached, wikiart.broken = False, {LOGIN}
    pass_time(client, 901)
    ask(client, "continue")

    # There would be no script for a work that starts.
    status = queue_until(
        client,
        lambda one: one["wikiart"] and one["wikiart"]["again_at"] > time.time() + 1_700,
    )
    assert status["wikiart"]["works"] == 1
    assert details(client, signac)["curation_status"] == "waiting"


def test_one_request_finds_out_whether_wikiart_answers_again(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    """It says that its limit is reached, but not until when."""
    welle = artwork_id(client, "Die Welle.jpg")
    wikiart.limit_reached = True
    ask_it: Turn = [("search_sources", {"where": "wikiart", "words": "Signac"})]
    scripts += [needing_wikiart(ask_it, saving()), needing_wikiart()]
    start(client, signac)
    start(client, welle)
    status = queue_until(client, lambda one: (one["wikiart"] or {}).get("works") == 2)
    assert 800 < status["wikiart"]["again_at"] - time.time() <= 900

    # Still not: no work starts, for which there would be no script.
    asked = len(wikiart.requests)
    pass_time(client, 901)
    ask(client, "continue")  # So that the queue looks now.
    status = queue_until(
        client,
        lambda one: one["wikiart"] and one["wikiart"]["again_at"] > time.time() + 1_700,
    )
    assert status["wikiart"]["works"] == 2
    assert [one["path"] for one in wikiart.requests[asked:]] == [LOGIN]

    wikiart.limit_reached = False
    scripts += [needing_wikiart(), needing_wikiart()]
    pass_time(client, 1_900)
    ask(client, "continue")  # So that the queue looks now.
    queue_until(client, lambda one: one["counts"]["waiting"] == 0)
    assert details(client, signac)["curation_status"] == "unable-to-match"
    # The works share the session of the one that tried.
    assert [one["path"] for one in wikiart.requests[asked + 1 :]] == [LOGIN]
