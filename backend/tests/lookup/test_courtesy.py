"""Asking every source in its pace, waiting when it is busy, and asking only once."""

from __future__ import annotations

import asyncio
from itertools import pairwise
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from artwall.core.config import Settings
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.pace import Priority
from artwall.lookup.picture import fetch_small_picture
from artwall.lookup.search import search
from artwall.lookup.source import FieldMapping, Limits, Source
from support.fake_source import BEDROOM, Answer, InTurns, Museum
from support.lookup_requests import (
    CHICAGO,
    NO_WIKIDATA,
    PICTURE_PATH,
    add_museum,
    listed,
    look_up,
    museum_source,
    picture,
)

# The pace


def test_limits_are_shown_and_restored(client: TestClient, museum: Museum) -> None:
    """Every source has them, filled in with what it allows."""
    sources = listed(client)
    chicago, met = sources[CHICAGO], sources["the-met"]
    assert (chicago["per_minute"], chicago["at_once"], chicago["known"]) == (
        60,
        1,
        True,
    )
    assert (met["per_minute"], met["default_per_minute"]) == (4_800, 4_800)
    assert met["limits_note"] == "The Met allows 80 a second."

    source_id = add_museum(client, museum, per_minute="1,200", at_once=2)
    own = listed(client)[source_id]
    assert (own["per_minute"], own["at_once"], own["known"]) == (1_200, 2, False)
    assert (own["default_per_minute"], own["default_at_once"]) == (60, 1)
    assert own["limits_note"].startswith("Artwall does not know")

    restored = museum.settings(per_minute=60, at_once=1)
    assert client.put(f"/api/sources/{source_id}", json=restored).status_code == 200
    own = listed(client)[source_id]
    assert (own["per_minute"], own["at_once"]) == (60, 1)


@pytest.mark.parametrize(
    ("field", "value"),
    [("per_minute", 0), ("per_minute", 6_001), ("per_minute", "many"), ("at_once", 4)],
)
def test_limits_are_checked(
    client: TestClient, museum: Museum, field: str, value: object
) -> None:
    response = client.post("/api/sources", json=museum.settings(**{field: value}))
    assert response.status_code == 422
    assert [problem["loc"][-1] for problem in response.json()["detail"]] == [field]


def test_every_request_counts_toward_the_pace(
    client: TestClient, museum: Museum
) -> None:
    """The search, the details of each result, and their pictures."""
    museum.answers["/search"] = {"objectIDs": [1, 2]}
    museum.answers["/objects/1"] = BEDROOM
    museum.answers["/objects/2"] = BEDROOM
    museum.answers[PICTURE_PATH] = picture()
    source_id = add_museum(
        client,
        museum,
        results_path="objectIDs",
        details_address=f"{museum.base}/objects/{{id}}",
        per_minute=300,
    )
    found = look_up(client, source_id)
    assert client.get(found[0]["picture_url"]).status_code == 200
    times = [request["at"] for request in museum.requests]
    assert len(times) == 4
    assert all(later - earlier >= 0.19 for earlier, later in pairwise(times))


def test_pictures_from_commons_count_toward_wikidata(tmp_path: Path) -> None:
    """Wikimedia limits all its sites together."""
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    wikidata = Source(
        id="wikidata",
        name="Wikidata",
        enabled=True,
        search_address="https://www.wikidata.org/w/api.php?search={query}",
        results_path="",
        details_address="",
        fields=FieldMapping(title="label"),
        limits=Limits(per_minute=100, at_once=1),
    )
    own = Source(**{**wikidata.__dict__, "id": "own", "limits": None})
    commons = httpx.URL("https://upload.wikimedia.org/wikipedia/commons/a.jpg")
    museum = httpx.URL("https://museum.example/a.jpg")

    async def pacers() -> None:
        from_own = courtesy.pacer(own, commons)
        assert from_own.limits == Limits(per_minute=200, at_once=1)
        assert courtesy.pacer(wikidata, commons) is from_own
        assert from_own.limits == Limits(per_minute=100, at_once=1)
        assert courtesy.pacer(own, museum) is not from_own

    asyncio.run(pacers())


# When a source is busy


def test_busy_source_says_how_long_and_waits_by_itself(
    client: TestClient, museum: Museum
) -> None:
    """Only that source: another one still answers."""
    museum.answers["/search"] = Answer({}, 429, {"Retry-After": "30"})
    museum.answers["/other"] = {"data": [BEDROOM]}
    busy = add_museum(client, museum)
    other = add_museum(
        client, museum, name="Other", search_address=f"{museum.base}/other?q={{query}}"
    )
    for _ in range(2):
        response = client.post(f"/api/sources/{busy}/search", json={"words": "bed"})
        assert response.status_code == 503
        assert response.json()["detail"] == "Museum is busy. Try again in 30 seconds."
        assert response.headers["retry-after"] == "30"
    assert museum.paths == ["/search"]
    assert len(look_up(client, other)) == 1


@pytest.mark.parametrize(
    ("status", "retry_after", "message"),
    [
        (503, None, "Museum is busy. Try again in 5 seconds."),
        (429, "120", "Museum is busy. Try again in 2 minutes."),
        (
            429,
            "Wed, 21 Oct 2015 07:28:00 GMT",
            "Museum is busy. Try again in 1 second.",
        ),
        # A source that asks for longer is asked again after an hour.
        (429, "999999", "Museum is busy. Try again in 60 minutes."),
    ],
)
def test_busy_answers_tell_the_wait(
    client: TestClient,
    museum: Museum,
    status: int,
    retry_after: str | None,
    message: str,
) -> None:
    headers = {"Retry-After": retry_after} if retry_after else {}
    museum.answers["/search"] = Answer({}, status, headers)
    response = client.post(
        f"/api/sources/{add_museum(client, museum)}/search", json={"words": "bed"}
    )
    assert (response.status_code, response.json()["detail"]) == (503, message)


def test_curator_waits_for_a_busy_source(tmp_path: Path, museum: Museum) -> None:
    """And asks again once it may, rather than going on without it."""
    museum.answers["/search"] = InTurns(
        [Answer({}, 429, {"Retry-After": "1"}), Answer({"data": [BEDROOM]})]
    )
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    found = asyncio.run(
        search(museum_source(museum), "bed", courtesy, priority=Priority.CURATOR)
    )
    assert [result.title for result in found] == ["The Bedroom"]
    first, second = (request["at"] for request in museum.requests)
    assert second - first >= 0.95


def test_curator_waits_for_a_busy_picture(tmp_path: Path, museum: Museum) -> None:
    museum.answers[PICTURE_PATH] = InTurns(
        [Answer({}, 429, {"Retry-After": "1"}), picture()]
    )
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    small = asyncio.run(
        fetch_small_picture(
            museum_source(museum),
            f"{museum.base}{PICTURE_PATH}",
            courtesy,
            priority=Priority.CURATOR,
        )
    )
    assert small.startswith(b"RIFF")
    assert museum.paths == [PICTURE_PATH, PICTURE_PATH]


# Remembering answers


def test_repeated_search_uses_what_was_kept(client: TestClient, museum: Museum) -> None:
    """Search again always asks the source."""
    source_id = add_museum(client, museum)
    look_up(client, source_id)
    museum.answers["/search"] = {"data": [{**BEDROOM, "title": "Changed"}]}
    [kept] = look_up(client, source_id)
    assert kept["title"] == "The Bedroom"
    assert museum.paths == ["/search"]

    response = client.post(
        f"/api/sources/{source_id}/search", json={"words": "the bedroom", "fresh": True}
    )
    assert response.json()["results"][0]["title"] == "Changed"
    [kept] = look_up(client, source_id)
    assert kept["title"] == "Changed"
    assert museum.paths == ["/search", "/search"]


def test_curator_uses_what_was_kept_too(tmp_path: Path, museum: Museum) -> None:
    courtesy = Courtesy(tmp_path, NO_WIKIDATA)
    source = museum_source(museum)
    asyncio.run(search(source, "bed", courtesy))
    asyncio.run(search(source, "bed", courtesy, priority=Priority.CURATOR))
    assert museum.paths == ["/search"]


def test_test_source_always_asks(client: TestClient, museum: Museum) -> None:
    source_id = add_museum(client, museum)
    look_up(client, source_id)
    settings = museum.settings(words="the bedroom", id=source_id)
    del settings["name"]
    assert client.post("/api/sources/test", json=settings).status_code == 200
    assert museum.paths == ["/search", "/search"]


def test_answers_are_kept_without_the_key(
    client: TestClient, museum: Museum, settings: Settings
) -> None:
    key = "s3cret-key-of-the-user"
    source_id = add_museum(
        client,
        museum,
        search_address=f"{museum.base}/search?q={{query}}&key={{key}}",
        key=key,
    )
    look_up(client, source_id)
    # By the address with a place for the key, so another key finds it too.
    changed = museum.settings(
        search_address=f"{museum.base}/search?q={{query}}&key={{key}}",
        key="another-key-of-the-user",
    )
    assert client.put(f"/api/sources/{source_id}", json=changed).status_code == 200
    look_up(client, source_id)
    assert museum.paths == ["/search"]
    kept = list((settings.data_dir / "source-answers").iterdir())
    assert kept and all(key.encode() not in path.read_bytes() for path in kept)


def test_busy_details_are_told_rather_than_left_out(
    client: TestClient, museum: Museum
) -> None:
    """Fewer results without a word would look like all there is."""
    museum.answers["/search"] = {"objectIDs": [1, 2]}
    museum.answers["/objects/1"] = BEDROOM
    museum.answers["/objects/2"] = Answer({}, 429, {"Retry-After": "30"})
    source_id = add_museum(
        client,
        museum,
        results_path="objectIDs",
        details_address=f"{museum.base}/objects/{{id}}",
        per_minute=6_000,
        at_once=2,
    )
    response = client.post(f"/api/sources/{source_id}/search", json={"words": "bed"})
    assert (response.status_code, response.json()["detail"]) == (
        503,
        "Museum is busy. Try again in 30 seconds.",
    )
