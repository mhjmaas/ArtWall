"""The Curator never changes what a user filled in, cleared, or removed."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from fastapi.testclient import TestClient

from support.curating import (
    curated,
    details,
    ended,
    running,
    saving,
    searching,
    start,
)
from support.scripted_model import Script

USER = {"type": "user"}


def edit(client: TestClient, artwork: str, changes: dict[str, Any]) -> None:
    response = client.patch(f"/api/art/{quote(artwork, safe='')}", json=changes)
    assert response.status_code == 200, response.text


def matching(signac: str) -> Script:
    return Script(
        [
            searching("Signac La Rochelle"),
            saving(signac, verdict="the same work", result=0),
        ]
    )


def test_what_a_user_filled_in_or_cleared_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    scripts.extend([matching(signac), matching(signac)])
    curated(client, signac)
    edit(client, signac, {"title": "Harbour at La Rochelle", "year": None})

    curated(client, signac)

    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "Harbour at La Rochelle",
        "Paul Signac",
        None,
    )
    assert work["origins"]["title"] == USER
    assert work["origins"]["year"] == USER
    assert work["curation_status"] == "curated"


def test_what_a_user_fills_in_while_the_curator_is_busy_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = matching(signac)
    script.hold_before = 1
    scripts.append(script)
    start(client, signac)
    running(client, signac)

    edit(client, signac, {"title": "Harbour at La Rochelle", "artist": "P. Signac"})
    script.gate.set()
    ended(client, signac)

    work = details(client, signac)
    assert (work["title"], work["artist"], work["year"]) == (
        "Harbour at La Rochelle",
        "P. Signac",
        1912,
    )
    assert work["origins"]["artist"] == USER


def test_a_tag_or_collection_that_a_user_removed_is_not_added_again(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    tagging = Script([saving(signac, tags=["harbour", "boats"])])
    scripts.extend([tagging, Script(tagging.turns)])
    curated(client, signac)
    edit(client, signac, {"tags": ["boats"]})

    curated(client, signac)

    assert details(client, signac)["tags"] == ["boats"]
