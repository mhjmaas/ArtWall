"""How long a picture to add waits, and what becomes of it."""

from __future__ import annotations

import asyncio
import errno
import threading
import time
import tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from artwall.adding import waiting
from artwall.adding.writing import FileBeingAdded
from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory
from support.pictures_to_add import (
    ADDRESS,
    described,
    is_there,
    picture,
    save,
    saved,
    sent,
    waiting_files,
)

HOUR = 3600


class Clock:
    """The time that pictures to add go by."""

    def __init__(self) -> None:
        self.time = time.time()

    def now(self) -> float:
        return self.time


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(waiting, "now", clock.now)
    return clock


def wait_until_gone(settings: Settings) -> None:
    deadline = time.monotonic() + 5
    while waiting_files(settings):
        assert time.monotonic() < deadline, "The picture is still there"
        time.sleep(0.01)


def test_a_dropped_picture_is_gone(client: TestClient, settings: Settings) -> None:
    id = sent(client, picture())["id"]
    other = sent(client, picture())["id"]
    assert client.delete(f"{ADDRESS}/{id}").status_code == 204
    assert not is_there(client, id)
    assert is_there(client, other)
    # Again is no error.
    assert client.delete(f"{ADDRESS}/{id}").status_code == 204


@pytest.mark.parametrize("id", ["..", "%2e%2e", "~Li4", "0" * 32, "0" * 31, "é"])
def test_an_id_never_leads_elsewhere(
    client: TestClient, settings: Settings, id: str
) -> None:
    catalog = settings.data_dir / "catalog.sqlite3"
    client.delete(f"{ADDRESS}/{id}")
    assert client.get(f"{ADDRESS}/{id}/preview").status_code == 404
    assert catalog.exists()


def test_a_picture_that_goes_while_it_is_asked_for_is_gone(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    id = sent(client, picture())["id"]
    calls = 0

    def now() -> float:
        # Asked for first to see how old it is, and then to mark it as used.
        nonlocal calls
        calls += 1
        if calls == 2:
            assert client.delete(f"{ADDRESS}/{id}").status_code == 204
        return time.time()

    monkeypatch.setattr(waiting, "now", now)
    assert not is_there(client, id)
    assert calls >= 2


def test_a_picture_goes_a_day_after_it_was_last_used(
    client: TestClient, settings: Settings, clock: Clock
) -> None:
    id = sent(client, picture())["id"]
    clock.time += 23 * HOUR
    assert is_there(client, id)
    clock.time += 23 * HOUR
    assert is_there(client, id)
    clock.time += 24 * HOUR
    assert not is_there(client, id)
    assert waiting_files(settings) == []


def test_a_waiting_picture_is_told_again(client: TestClient) -> None:
    """The page that sent it may be gone, and with it all that it knew."""
    received = sent(client, described("At Sea", "Ada Painter"), "Harbor.jpg")
    asked = client.get(f"{ADDRESS}/{received['id']}")
    assert asked.status_code == 200
    assert asked.json() == received


def test_asking_about_a_picture_keeps_it(client: TestClient, clock: Clock) -> None:
    address = f"{ADDRESS}/{sent(client, picture())['id']}"
    for _ in range(3):
        clock.time += 23 * HOUR
        assert client.get(address).status_code == 200
    clock.time += 24 * HOUR
    gone = client.get(address)
    assert gone.status_code == 404
    assert gone.json()["detail"]["kind"] == "picture-gone"


def test_a_saved_picture_does_not_wait_any_more(client: TestClient) -> None:
    id = sent(client, picture())["id"]
    saved(client, id)
    gone = client.get(f"{ADDRESS}/{id}")
    assert gone.status_code == 404
    assert gone.json()["detail"]["kind"] == "picture-gone"


@pytest.mark.parametrize("works", [True, False])
def test_asking_about_a_picture_that_is_being_saved_waits_for_that(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, works: bool
) -> None:
    """Only then is it known whether there is still something to go on with."""
    id = sent(client, picture())["id"]
    writing, go_on = threading.Event(), threading.Event()
    write = FileBeingAdded.write

    def slow_write(self: FileBeingAdded, original: Path) -> None:
        writing.set()
        assert go_on.wait(5)
        if not works:
            raise OSError(errno.ENOSPC, "No space left")
        write(self, original)

    monkeypatch.setattr(FileBeingAdded, "write", slow_write)
    with ThreadPoolExecutor() as at_once:
        saving = at_once.submit(save, client, id)
        assert writing.wait(5)
        asking = at_once.submit(client.get, f"{ADDRESS}/{id}")
        try:
            with pytest.raises(TimeoutError):
                asking.result(timeout=0.2)
        finally:
            go_on.set()
        assert saving.result().status_code == (200 if works else 507)
        assert asking.result().status_code == (404 if works else 200)


def test_a_picture_survives_a_restart_for_a_day(
    client_factory: ClientFactory, settings: Settings, clock: Clock
) -> None:
    with client_factory() as client:
        id = sent(client, picture())["id"]
    with client_factory() as client:
        assert is_there(client, id)
    clock.time += 25 * HOUR
    with client_factory():
        wait_until_gone(settings)


def test_an_old_picture_goes_while_artwall_runs(
    client_factory: ClientFactory,
    settings: Settings,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(waiting, "LOOK_EVERY_SECONDS", 0.01)
    with client_factory() as client:
        sent(client, picture())
        clock.time += 25 * HOUR
        wait_until_gone(settings)


def test_what_a_crash_left_goes_at_the_next_start(
    client_factory: ClientFactory, settings: Settings
) -> None:
    root = settings.data_dir / "pictures-to-add"
    in_part, unreadable = root / f".{'a' * 32}", root / ("b" * 32)
    for folder in (in_part, unreadable):
        folder.mkdir(parents=True)
        (folder / "original").write_bytes(b"half")
    (unreadable / "about.json").write_text("{", encoding="utf-8")
    with client_factory():
        wait_until_gone(settings)


Message = dict[str, Any]


async def _send_through(app: Any, receive: Any) -> list[Message]:
    """Send a request as the server does, part by part."""
    answers: list[Message] = []

    async def tell(message: Message) -> None:
        answers.append(message)

    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "path": ADDRESS,
        "raw_path": ADDRESS.encode(),
        "root_path": "",
        "scheme": "http",
        "query_string": b"name=Harbor.jpg",
        "headers": [],
        "client": ("127.0.0.1", 1),
        "server": ("127.0.0.1", 80),
    }
    await app(scope, receive, tell)
    return answers


def test_a_large_file_is_not_held_in_memory_and_others_go_on(
    settings: Settings,
) -> None:
    app = create_app(settings)
    parts = 100
    arrived = 0

    async def run() -> int:
        async def receive() -> Message:
            nonlocal arrived
            arrived += 1
            if arrived % 25 == 0:
                transport = httpx.ASGITransport(app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://artwall"
                ) as other:
                    assert (await other.get("/api/art")).status_code == 200
            body = bytes(1_000_000)
            return {"type": "http.request", "body": body, "more_body": arrived < parts}

        tracemalloc.start()
        try:
            answers = await _send_through(app, receive)
            assert answers[0]["status"] == 415
            return tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    with TestClient(app):
        most = asyncio.run(run())
    assert arrived == parts
    assert most < 20_000_000


def test_a_picture_that_nobody_waits_for_any_more_goes(settings: Settings) -> None:
    """All of it arrived, but the page was left before it heard the ID."""
    app = create_app(settings)

    async def run() -> None:
        messages = [
            {"type": "http.request", "body": picture(), "more_body": False},
            {"type": "http.disconnect"},
        ]

        async def receive() -> Message:
            return messages.pop(0) if len(messages) > 1 else messages[0]

        await _send_through(app, receive)

    with TestClient(app):
        asyncio.run(run())
    assert waiting_files(settings) == []


def test_a_file_of_a_connection_that_breaks_leaves_nothing(
    settings: Settings,
) -> None:
    app = create_app(settings)
    kept: list[list[Path]] = []

    async def run() -> None:
        messages = [
            {"type": "http.request", "body": bytes(3_000_000), "more_body": True},
            {"type": "http.request", "body": bytes(3_000_000), "more_body": True},
            {"type": "http.disconnect"},
        ]

        async def receive() -> Message:
            kept.append(waiting_files(settings))
            return messages.pop(0)

        await _send_through(app, receive)

    with TestClient(app):
        asyncio.run(run())
    assert kept[-1] != []  # It was being written.
    assert waiting_files(settings) == []
