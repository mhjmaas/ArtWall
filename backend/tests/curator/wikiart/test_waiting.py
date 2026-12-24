"""Works that need WikiArt once it was asked as often as it allows in an hour: they
wait, and the Curator does others meanwhile."""

from __future__ import annotations

import time
from urllib.parse import quote

from fastapi.testclient import TestClient

from support.curating import (
    choosing_each,
    details,
    looking_at,
    saving,
    searching,
    start,
    statuses,
)
from support.curator_runs import artwork_id
from support.fake_wikiart import WikiArt
from support.queue_requests import ask, queue_status, queue_until
from support.scripted_model import Script


def allow(client: TestClient, per_hour: int) -> None:
    """Set how often WikiArt can be asked in an hour."""
    limits = {"per_minute": 6_000, "per_hour": per_hour}
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200


def needing_wikiart() -> Script:
    """A model that finds nothing in the museum, and asks WikiArt."""
    return Script(
        [
            searching("Signac La Rochelle"),
            [("search_sources", {"where": "wikiart", "words": "Signac La Rochelle"})],
        ]
    )


def test_a_work_waits_for_wikiart_while_the_others_go_on(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    client.put("/api/curator/log", json={"on": True})
    allow(client, 1)  # Checking the keys took it.
    before = details(client, signac)
    needs = needing_wikiart()
    scripts.extend([choosing_each(), needs, choosing_each()])

    ask(client, "start")
    queue_until(client, lambda one: one["wikiart"] is not None and not scripts)
    status = queue_until(client, lambda one: one["counts"]["waiting"] == 1)

    assert status["wikiart"]["works"] == 1
    assert status["wikiart"]["per_hour"] == 1
    assert 3_000 < status["wikiart"]["again_at"] - time.time() <= 3_600
    assert status["state"] == "working"
    assert status["counts"]["unable-to-match"] == 2
    # It stopped at once, rather than let the model go on without WikiArt.
    assert len(needs.requests) == 2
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
    assert statuses(client)[signac]["waiting"] is True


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

    done = needing_wikiart()
    done.turns += [
        looking_at(signac),
        saving(verdict="the same work", result=0),
    ]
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
