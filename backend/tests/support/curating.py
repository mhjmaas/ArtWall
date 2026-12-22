"""Test helpers that have the Curator curate one artwork, with a scripted model:
once, as the queue does, or through the queue."""

from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import quote

from fastapi.testclient import TestClient

from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.queue.entries import Queued
from artwall.curator.curating.work import curate_work
from support.scripted_model import Calls, Script, Turn

# A work of the fake museum that is the same as the Signac in the art root.
LA_ROCHELLE = {
    "id": 1,
    "title": "La Rochelle",
    "artist_title": "Paul Signac",
    "date_start": 1912,
    "style_title": "Pointillism",
    "short_description": (
        "<p>A harbour at La Rochelle in small dots of colour. Boats lie at the quay"
        " under a light sky. Signac painted the port many times.</p>"
    ),
    "term_titles": ["harbour", "boats"],
    "image_id": "1/rochelle",
}
# Another work of the same place, which is not the same work.
ENTRANCE = {
    **LA_ROCHELLE,
    "id": 2,
    "title": "Entrance to the Port of La Rochelle",
    "date_start": 1921,
    "short_description": None,
    "image_id": "2/entrance",
}
# One with the same title, of which the museum tells less.
BARE_LA_ROCHELLE = {**ENTRANCE, "title": "La Rochelle", "style_title": None}
LA_ROCHELLE_PICTURE = "/pictures/1/rochelle.jpg"
# What a model chooses from the lists for every work, as its goal asks, so that a test
# that is about something else gets no questions about it. None leaves one out.
CHOSEN: dict[str, Any] = {"style": "Impressionism", "tags": ["harbour"]}
MUSEUM_LINK = "https://museum.example/works/{}"


def searching(words: str) -> Turn:
    """A turn that searches the sources."""
    return [("search_sources", {"words": words})]


def found(script: Script, number: int = 0) -> str:
    """Return the reference of a result that the searches of the task found."""
    references = [
        result["reference"]
        for answer in script.answers
        if isinstance(answer, dict)
        for one in answer.get("sources", [])
        for result in one.get("results", [])
    ]
    return references[number]


def looking_at(artwork: str, number: int = 0) -> Turn:
    """A turn that looks at the user's picture and that of a result, given by its
    number among those that were found."""

    def calls(script: Script) -> Calls:
        return [
            ("look_at_picture", {"id": artwork}),
            ("look_at_found_picture", {"reference": found(script, number)}),
        ]

    return calls


def saving(artwork: str, **details: Any) -> Turn:
    """A turn that saves details, with what is chosen from the lists for every work
    unless the test gives something else. A result given by its number among those that
    were found is told by its reference, as the model has it."""
    by_number = ("result", "description_from", "style_from")

    def calls(script: Script) -> Calls:
        given = {
            name: found(script, value)
            if name in by_number and isinstance(value, int)
            else value
            for name, value in details.items()
        }
        if "considered" in given:
            given["considered"] = [
                {"result": found(script, number), "why": why}
                for number, why in given["considered"]
            ]
        return [
            (
                "save_details",
                {
                    "id": artwork,
                    "verdict": "no clear match",
                    "notes": "Nothing clear.",
                    **CHOSEN,
                    **given,
                },
            )
        ]

    return calls


def statuses(client: TestClient) -> dict[str, Any]:
    """Return how the Curator does with each work that it curates now or did."""
    response = client.get("/api/curator/curating")
    assert response.status_code == 200, response.text
    works: dict[str, Any] = response.json()["works"]
    return works


def start(client: TestClient, artwork: str) -> dict[str, Any]:
    """Ask the Curator to curate a work now."""
    response = client.post("/api/curator/curating", json={"id": artwork})
    assert response.status_code == 202, response.text
    found: dict[str, Any] = response.json()
    return found


def curated(
    client: TestClient, artwork: str, choices: Choices = EVERYTHING
) -> dict[str, Any]:
    """Curate a work once, as the queue does, and return how it ended."""
    curator = client.app.state.curator  # type: ignore[attr-defined]
    work = Queued(artwork, choices, 0)
    portal = client.portal  # type: ignore[attr-defined]
    result = portal.call(curate_work, curator, work, lambda _: None)
    return {"result": result.result, "message": result.message}


def running(client: TestClient, artwork: str, timeout: float = 10) -> None:
    """Wait until the queue curates a work."""
    deadline = time.monotonic() + timeout
    while not statuses(client).get(artwork, {}).get("running"):
        if time.monotonic() > deadline:
            raise AssertionError(f"The Curator did not start: {statuses(client)}")
        time.sleep(0.01)


def ended(client: TestClient, artwork: str, timeout: float = 10) -> dict[str, Any]:
    """Wait until the queue is done with a work, and return how it ended."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status = statuses(client).get(artwork)
        if status and not (status["running"] or status["waiting"]) and status["ended"]:
            found: dict[str, Any] = status["ended"]
            return found
        time.sleep(0.01)
    raise AssertionError(f"The Curator did not finish: {statuses(client)}")


def details(client: TestClient, artwork: str) -> dict[str, Any]:
    """Return everything that is stored about a work."""
    response = client.get(f"/api/art/{quote(artwork, safe='')}")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def edit(client: TestClient, artwork: str, changes: dict[str, Any]) -> None:
    """Save what a user changed about a work."""
    response = client.patch(f"/api/art/{quote(artwork, safe='')}", json=changes)
    assert response.status_code == 200, response.text


def matching_each(words: str) -> Script:
    """A model that searches once, and finds the first result the same work as each
    work of its task, after looking at the pictures. So it has to see pictures, and
    the museum to have one of La Rochelle."""

    def works(script: Script) -> list[str]:
        return re.findall(r"“(sha256:[^”]+)”", str(script.first_request()))

    def look_at_each(script: Script) -> Calls:
        return [
            ("look_at_found_picture", {"reference": found(script)}),
            *(("look_at_picture", {"id": artwork}) for artwork in works(script)),
        ]

    def save_each(script: Script) -> Calls:
        return [
            (
                "save_details",
                {
                    "id": artwork,
                    "verdict": "the same work",
                    "result": found(script),
                    "notes": "The file name gives the title.",
                    **CHOSEN,
                },
            )
            for artwork in works(script)
        ]

    return Script([searching(words), look_at_each, save_each])


def choosing_each(**chosen: Any) -> Script:
    """A model that does not search, and saves what it chose for each work of its
    task, without a match."""

    def save_each(script: Script) -> Calls:
        asked = str(script.first_request())
        return [
            (
                "save_details",
                {
                    "id": artwork,
                    "verdict": "no clear match",
                    "notes": "Chosen from the lists.",
                    **CHOSEN,
                    **chosen,
                },
            )
            for artwork in re.findall(r"“(sha256:[^”]+)”", asked)
        ]

    return Script([save_each])
