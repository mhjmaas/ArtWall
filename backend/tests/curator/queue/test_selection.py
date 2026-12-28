"""Curating a selection or everything again over HTTP: choosing the works on the
wall and what to look at, with scripted models in place of a real one."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.curating import choosing_each, details, matching_each, start
from support.curator_runs import artwork_id
from support.list_requests import add
from support.queue_requests import ask, queue_status, queue_until
from support.scripted_model import Script

SELECTION = "/api/curator/queue/selection"


def test_choosing_the_works_on_the_wall_tells_how_many_are_art(
    client: TestClient,
) -> None:
    everything = client.get(SELECTION)
    by_artist = client.get(SELECTION, params={"folder": "By Artist"})

    assert everything.status_code == 200, everything.text
    assert everything.json() == {"works": 5, "art": 3, "checked": 0}
    assert by_artist.json() == {"works": 2, "art": 2, "checked": 0}


def test_the_chosen_art_waits_in_the_queue(
    client: TestClient,
) -> None:
    ask(client, "pause")
    welle = artwork_id(client, "Die Welle.jpg")
    start(client, welle)

    added = client.post(
        SELECTION,
        params={"folder": "By Artist"},
        json={"parts": ["collections"], "again": False, "checked": False},
    )

    assert added.status_code == 200, added.text
    assert added.json()["added"] == 2
    assert queue_status(client)["counts"]["waiting"] == 3


def test_without_a_model_or_anything_to_look_at_nothing_is_queued(
    client: TestClient,
) -> None:
    nothing = client.post(
        SELECTION, json={"parts": [], "again": False, "checked": False}
    )
    client.delete("/api/curator/model")
    no_model = client.post(
        SELECTION, json={"parts": ["style"], "again": False, "checked": False}
    )

    assert nothing.status_code == 422
    assert no_model.status_code == 409
    assert no_model.json()["detail"] == told("no-model")
    assert queue_status(client)["counts"]["waiting"] == 0


def test_a_new_collection_for_all_art_does_not_look_the_works_up_again(
    client: TestClient, scripts: list[Script]
) -> None:
    add(client, "collections", "Quiet harbours")
    scripts.extend(matching_each("La Rochelle") for _ in range(3))
    scripts.extend(choosing_each(collections=["Quiet harbours"]) for _ in range(3))
    ask(client, "start")
    queue_until(client, lambda status: status["state"] == "done")
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    before = details(client, signac)
    offered = list(scripts)

    queued = client.post(
        SELECTION, json={"parts": ["collections"], "again": False, "checked": False}
    )

    assert queued.json()["added"] == 3
    queue_until(client, lambda status: status["state"] == "done")
    after = details(client, signac)
    assert after["collections"] == ["Quiet harbours"]
    assert (after["title"], after["artist"], after["curation_status"]) == (
        before["title"],
        before["artist"],
        "curated",
    )
    assert all("search_sources" not in script.offered[0] for script in offered)


def _curate_all(client: TestClient, scripts: list[Script]) -> None:
    scripts.extend(matching_each("La Rochelle") for _ in range(3))
    ask(client, "start")
    queue_until(client, lambda status: status["state"] == "done")


def _again(client: TestClient, **choices: Any) -> int:
    asked = {"parts": ["details"], "again": True, "checked": False, **choices}
    queued = client.post(SELECTION, json=asked)
    assert queued.status_code == 200, queued.text
    added: int = queued.json()["added"]
    queue_until(client, lambda status: status["state"] == "done")
    return added


def test_a_new_run_without_a_match_keeps_the_earlier_match_and_says_what_it_tried(
    client: TestClient, scripts: list[Script]
) -> None:
    _curate_all(client, scripts)
    tried = "Searched again with other words; no result was the same work."
    scripts.extend(choosing_each(notes=tried) for _ in range(3))

    _again(client)

    signac = details(client, artwork_id(client, "Paul Signac - La Rochelle.jpg"))
    assert (signac["title"], signac["artist"]) == ("La Rochelle", "Paul Signac")
    assert signac["curation_status"] == "curated"
    # Only the Curator looked at the pictures of the earlier match.
    still = "The match from before stays, and is still not confirmed."
    assert signac["curators_notes"] == f"{tried} {still}"


def test_works_that_the_user_checked_are_left_out_unless_asked_and_keep_their_values(
    client: TestClient, scripts: list[Script]
) -> None:
    _curate_all(client, scripts)
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    edited = client.patch(
        f"/api/art/{quote(signac, safe='')}", json={"title": "My harbour"}
    )
    assert edited.status_code == 200, edited.text
    scripts.extend(matching_each("La Rochelle") for _ in range(5))

    left_out = _again(client)
    with_checked = _again(client, checked=True)

    assert (left_out, with_checked) == (2, 3)
    work = details(client, signac)
    assert (work["title"], work["artist"]) == ("My harbour", "Paul Signac")
    assert work["origins"]["title"] == {"type": "user"}


def test_the_chosen_works_stay_chosen_while_their_status_changes(
    client: TestClient, scripts: list[Script]
) -> None:
    _curate_all(client, scripts)
    add(client, "collections", "Quiet harbours")
    scripts.extend(choosing_each(collections=["Quiet harbours"]) for _ in range(3))

    queued = client.post(
        SELECTION,
        params={"status": "curated"},
        json={"parts": ["collections"], "again": True, "checked": False},
    )

    assert queued.json()["added"] == 3
    queue_until(client, lambda status: status["state"] == "done")
    chosen = client.get("/api/art", params={"collection": "sidecar:Quiet harbours"})
    assert chosen.json()["total"] == 3
