"""What the Curator may change about a picture that a user added with details."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import EVERYTHING, Choices, chosen
from support.curating import LA_ROCHELLE, curated, details, saving, searching
from support.fake_source import Museum
from support.lookup_requests import look_up
from support.pictures_to_add import described, saved, sent
from support.scripted_model import Script

USER = {"type": "user"}


def matching(**chosen_too: Any) -> Script:
    return Script(
        [
            searching("Signac La Rochelle"),
            saving(verdict="the same work", result=0, **chosen_too),
        ]
    )


def queued(client: TestClient, artwork: str) -> Choices:
    """Return what the queue has the Curator look at for a work."""
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    [work] = [one for one in queue.take(100) if one.artwork_id == artwork]
    choices: Choices = work.choices
    queue.release(artwork)
    return choices


@pytest.fixture(autouse=True)
def paused(client: TestClient) -> None:
    """Keep the app from taking a work from the queue before a test does."""
    client.app.state.catalog.queue.set_paused(True)  # type: ignore[attr-defined]


@pytest.fixture(params=[True, False], ids=["started before", "started after"])
def started_before(request: pytest.FixtureRequest) -> bool:
    """Whether the first run was started before the picture was added."""
    return bool(request.param)


def test_only_what_the_file_told_and_what_is_missing_changes(
    client: TestClient, scripts: list[Script], museum: Museum, started_before: bool
) -> None:
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    if started_before:
        queue.start_run()
    museum.answers["/search"] = {
        "data": [{**LA_ROCHELLE, "style_title": "Cubism", "date_start": 1899}]
    }
    source = client.get("/api/sources").json()["sources"][-1]["id"]
    [found] = look_up(client, source)
    museum.answers["/search"] = {"data": [LA_ROCHELLE]}
    id = sent(client, described("La Rochele", "Signac", "harbour;Quay"))["id"]
    work = saved(
        client,
        id,
        "By Artist",
        None,
        artist="P. Signac",
        year=1899,
        tags=["harbour"],
        found={"year": found["reference"]},
    )["artwork"]["id"]
    if not started_before:
        queue.start_run()
    scripts.append(matching(tags=["harbour", "boats"]))

    curated(client, work, queued(client, work))

    after = details(client, work)
    # From the file, so it is corrected. The style was empty.
    assert after["title"] == "La Rochelle"
    assert after["style"]
    # The user typed the one, and took the other from the museum.
    assert (after["artist"], after["origins"]["artist"]) == ("P. Signac", USER)
    assert after["year"] == 1899
    assert after["origins"]["year"]["type"] == "source"
    assert "Quay" not in after["tags"]

    scripts.append(matching())
    curated(client, work, EVERYTHING)
    assert details(client, work)["year"] == 1912


def test_what_was_cleared_stays_empty_and_what_was_taken_off_stays_away(
    client: TestClient, scripts: list[Script]
) -> None:
    client.app.state.catalog.queue.start_run()  # type: ignore[attr-defined]
    id = sent(client, described("La Rochelle", "Paul Signac", "harbour;boats"))["id"]
    added = saved(client, id, "By Artist", None, artist=None, tags=["harbour"])
    work = added["artwork"]["id"]
    scripts.append(matching(tags=["harbour", "boats"]))

    curated(client, work, queued(client, work))

    after = details(client, work)
    assert (after["artist"], after["origins"]["artist"]) == (None, USER)
    assert after["year"] == 1912
    assert after["tags"] == ["harbour"]


def test_asking_to_curate_again_looks_at_everything(
    client: TestClient, museum: Museum
) -> None:
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    queue.start_run()
    source = client.get("/api/sources").json()["sources"][-1]["id"]
    found = look_up(client, source)[0]
    id = sent(client, described(None))["id"]
    work = saved(
        client, id, "By Artist", None, year=1912, found={"year": found["reference"]}
    )["artwork"]["id"]
    assert queued(client, work) != EVERYTHING
    queue.add([work], "chosen", EVERYTHING)
    assert queued(client, work) == EVERYTHING


@pytest.mark.parametrize("again", [True, False])
def test_the_first_run_keeps_what_was_asked_again(
    client: TestClient, museum: Museum, again: bool
) -> None:
    queue = client.app.state.catalog.queue  # type: ignore[attr-defined]
    source = client.get("/api/sources").json()["sources"][-1]["id"]
    found = look_up(client, source)[0]
    id = sent(client, described(None))["id"]
    work = saved(
        client, id, "By Artist", None, year=1912, found={"year": found["reference"]}
    )["artwork"]["id"]
    queue.add([work], "chosen", chosen(["details"], again=again))
    queue.start_run()
    choices = queued(client, work)
    assert choices.is_everything
    assert ("details" in choices.keeps_found) is not again
    assert "style" in choices.keeps_found
