"""Stopping what a user asked a source for and then left, so that it does not hold up
what they ask for next. A source answers one request at a time here."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from typing import Any

from fastapi.testclient import TestClient

from support.fake_source import BEDROOM, Answer, Museum
from support.lookup_requests import PICTURE_PATH, add_museum, look_up, picture


@contextmanager
def held(museum: Museum, path: str) -> Iterator[None]:
    """Have the museum keep whoever asks for this path waiting for its answer."""
    gate = threading.Event()
    museum.answers[path] = Answer(stream=lambda _: gate.wait(20) and None)
    try:
        yield
    finally:
        gate.set()


def ask_and_leave(
    client: TestClient, museum: Museum, method: str, path: str, body: object = None
) -> None:
    """Send a request as a browser does, close it once the museum has it, and see that
    Artwall stops then.

    The test client itself cannot leave, so this speaks to the app directly.
    """
    portal = client.portal
    assert portal is not None
    left = portal.call(asyncio.Event)
    content = [{"type": "http.request", "body": json.dumps(body).encode()}]

    async def receive() -> dict[str, Any]:
        if content:
            return content.pop()
        await left.wait()
        return {"type": "http.disconnect"}

    async def send(_: object) -> None:
        pass

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
    }
    before = len(museum.requests)
    asking: Future[None] = portal.start_task_soon(client.app, scope, receive, send)
    with museum.asked:
        assert museum.asked.wait_for(lambda: len(museum.requests) > before, 5)
    portal.call(left.set)
    asking.result(3)  # Sooner than Artwall gives a source up.


def test_a_search_that_was_left_makes_room_for_the_next(
    client: TestClient, museum: Museum
) -> None:
    source = add_museum(client, museum)
    search = f"/api/sources/{source}/search"
    with held(museum, "/search"):
        ask_and_leave(client, museum, "POST", search, {"words": "old"})
        museum.answers["/search"] = {"data": [BEDROOM]}
        assert look_up(client, source, "new")[0]["title"] == "The Bedroom"


def test_a_picture_that_was_left_makes_room_for_a_search(
    client: TestClient, museum: Museum
) -> None:
    """A new search takes the results away, with the pictures that still load."""
    source = add_museum(client, museum)
    [found] = look_up(client, source, "old")
    small = f"/api/lookup/pictures/{found['reference']}"
    with held(museum, PICTURE_PATH):
        ask_and_leave(client, museum, "GET", small)
        assert look_up(client, source, "new")
    # Nothing of the picture was kept, so it still loads when it shows again.
    museum.answers[PICTURE_PATH] = picture()
    assert client.get(small).status_code == 200


def test_a_test_that_was_left_makes_room_for_the_next(
    client: TestClient, museum: Museum
) -> None:
    source = add_museum(client, museum)
    settings = museum.settings(words="old", id=source)
    del settings["name"]
    with held(museum, "/search"):
        ask_and_leave(client, museum, "POST", "/api/sources/test", settings)
        museum.answers["/search"] = {"data": [BEDROOM]}
        assert look_up(client, source, "new")


def test_what_was_left_halfway_is_not_kept_as_an_answer(
    client: TestClient, museum: Museum
) -> None:
    source = add_museum(client, museum)
    search = f"/api/sources/{source}/search"
    with held(museum, "/search"):
        ask_and_leave(client, museum, "POST", search, {"words": "the same"})
    museum.answers["/search"] = {"data": [BEDROOM]}
    assert len(look_up(client, source, "the same")) == 1
