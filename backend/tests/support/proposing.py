"""Test helpers that ask the Curator to propose the lists, and follow it."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.starter_lists import starter_entries
from artwall.catalog.lists.entries import LIST_NAMES
from artwall.catalog.lists.proposing.proposal import Proposal
from artwall.catalog.lists.proposing.proposed import ProposedEntry, ProposedLists
from artwall.catalog.store import Catalog
from support.scripted_model import Turn

# Looks into the folder that holds most of the art of the Curator's tests.
LOOK_AT_SIGNAC: Turn = [("find_art", {"folders": ["By Artist/Signac"]})]


def entry(name: str, reason: str = "From the folder Seascapes") -> dict[str, str]:
    """An entry as the model proposes it."""
    return {"name": name, "what_belongs_here": f"Works of {name}.", "reason": reason}


def proposing(**lists: list[dict[str, Any]]) -> Turn:
    """A turn that proposes the lists."""
    return [
        (
            "propose_lists",
            {"styles": [], "tags": [], "collections": [], **lists},
        )
    ]


def work(client: TestClient) -> dict[str, Any]:
    """Return how the proposing goes."""
    response = client.get("/api/curator/lists")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def start(client: TestClient) -> dict[str, Any]:
    """Ask the Curator to propose the lists."""
    response = client.post("/api/curator/lists")
    assert response.status_code == 202, response.text
    found: dict[str, Any] = response.json()
    return found


def until(
    client: TestClient, wanted: Callable[[dict[str, Any]], bool], timeout: float = 10
) -> dict[str, Any]:
    """Wait until the status of the proposing is as wanted, and return it."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        found = work(client)
        if wanted(found):
            return found
        time.sleep(0.02)
    raise AssertionError(f"The proposing did not get there: {work(client)}")


def finished(client: TestClient) -> dict[str, Any]:
    """Wait until the Curator no longer proposes, and return how it ended."""
    return until(client, lambda found: not found["running"])


def proposal(client: TestClient) -> dict[str, Any]:
    """Return what waits for the user: a proposal, and suggestions."""
    response = client.get("/api/lists/proposal")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def waiting(client: TestClient, **lists: list[str]) -> None:
    """Keep a proposal for the user, as the Curator does, with the starter
    entries that it leaves out."""
    starter = {
        list_name: {one.names["en"]: one.sentences["en"] for one in entries}
        for list_name, entries in starter_entries().items()
    }
    proposed: ProposedLists = {
        list_name: tuple(
            ProposedEntry(
                name,
                starter[list_name].get(name, f"Works of {name}."),
                "From the folder Albums",
                name in starter[list_name],
            )
            for name in lists.get(f"{list_name}s", [])
        )
        for list_name in LIST_NAMES
    }
    left_out: ProposedLists = {
        list_name: tuple(
            ProposedEntry(name, description, "", True)
            for name, description in starter[list_name].items()
            if name not in lists.get(f"{list_name}s", [])
        )
        for list_name in LIST_NAMES
    }
    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.lists.keep_proposal(Proposal(proposed, left_out, 1, 1))


def confirmed(
    client: TestClient, **lists: list[str | dict[str, str]]
) -> dict[str, Any]:
    """Confirm a proposal with these entries, and return the lists."""
    response = client.post("/api/lists/proposal/confirm", json=chosen(lists))
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def chosen(lists: dict[str, list[str | dict[str, str]]]) -> dict[str, Any]:
    """The entries that a user keeps, each a name or a name with a description."""
    return {
        list_name: [
            one
            if isinstance(one, dict)
            else {"name": one, "description": f"Works of {one}."}
            for one in lists.get(list_name, [])
        ]
        for list_name in ("styles", "tags", "collections")
    }
