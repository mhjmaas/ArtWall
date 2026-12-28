"""Trying the Curator on a few works first, from the first-time setup."""

from __future__ import annotations

from collections import Counter

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.curating import choosing_each, details
from support.curator_runs import only_sources
from support.queue_requests import queue_status, queue_until
from support.scripted_model import Script


def test_it_curates_twelve_works_from_different_folders_and_then_waits(
    client: TestClient, scripts: list[Script]
) -> None:
    only_sources(client)
    scripts.extend(choosing_each() for _ in range(12))

    response = client.post("/api/first-setup/try")

    assert response.status_code == 200, response.text
    tried = response.json()
    assert tried["step"] == "tried"
    assert client.get("/api/first-setup").json()["tried"] == tried["tried"]
    folders = [details(client, work)["folder"] for work in tried["tried"]]
    assert len(set(folders[:3])) == 3
    assert Counter(folders) == {"By Artist/Signac": 8, "Portraits": 2, "Seascapes": 2}
    # The last work counts a moment before the queue is at rest.
    waited = queue_until(
        client,
        lambda status: (
            status["counts"]["unable-to-match"] == 12 and status["state"] != "working"
        ),
    )
    assert waited["state"] == "not-started"
    assert waited["more"] == 2


def test_without_a_model_nothing_is_tried(client: TestClient) -> None:
    client.delete("/api/curator/model")

    refused = client.post("/api/first-setup/try")

    assert refused.status_code == 409
    assert refused.json()["detail"] == told("no-model")
    assert client.get("/api/first-setup").json()["tried"] == []
    assert queue_status(client)["counts"]["waiting"] == 0
