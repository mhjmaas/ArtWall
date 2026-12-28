"""Choosing the language of Artwall, through the API: what is offered, and what keeps
it."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from contextlib import closing
from typing import Any

from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import told
from artwall.core.config import Settings
from support.client import wait_for_initial_scan
from support.edit_requests import save
from support.language_requests import language, speak
from support.list_requests import lists, names
from support.told_codes import refused_fields

FILE = "language.json"


def snapshot(client: TestClient) -> int:
    number: int = client.get("/api/art").json()["snapshot"]
    return number


def test_it_is_english_until_somebody_chooses(
    client: TestClient, settings: Settings
) -> None:
    """Each language has its own name, so that whoever speaks it finds it."""
    assert language(client) == {
        "chosen": "en",
        "offered": [
            {"code": "en", "name": "English"},
            {"code": "nl", "name": "Nederlands"},
        ],
        "works_lacking": 0,
        "is_chosen": False,
        "because_of_home_assistant": None,
    }
    assert not (settings.data_dir / FILE).exists()


def test_the_choice_outlives_a_restart(client: TestClient, settings: Settings) -> None:
    speak(client, "nl")

    with TestClient(create_app(settings)) as again:
        assert language(again)["chosen"] == "nl"
        assert "haven" in names(lists(again), "tags")


def test_what_is_not_offered_is_refused(client: TestClient) -> None:
    for wrong in ("fi", "NL", ""):
        response = client.put("/api/language", json={"language": wrong})
        assert refused_fields(response) == {"language": told("language-not-offered")}
    assert client.put("/api/language", json={}).status_code == 422
    assert language(client)["chosen"] == "en"


def test_a_switch_is_a_new_snapshot_that_every_page_hears_of(
    client: TestClient,
) -> None:
    before = snapshot(client)
    assert client.get("/api/scan/status").json()["language"] == "en"

    speak(client, "nl")

    assert snapshot(client) == before + 1
    status = client.get("/api/scan/status").json()
    assert (status["language"], status["snapshot"]) == ("nl", before + 1)

    # Nothing changes for anybody.
    speak(client, "nl")
    assert snapshot(client) == before + 1


def test_another_page_hears_of_a_switch_by_the_events(client: TestClient) -> None:
    """The stream itself has no end, so this listens to what it tells."""
    manager = client.app.state.scan_manager  # type: ignore[attr-defined]

    async def told_meanwhile() -> list[tuple[str, int]]:
        events, unsubscribe = manager.subscribe()
        await asyncio.to_thread(speak, client, "nl")
        heard = []
        while not heard or heard[-1][0] != "nl":
            status = await asyncio.wait_for(events.get(), timeout=5)
            heard.append((status["language"], status["snapshot"]))
        unsubscribe()
        return heard

    before = snapshot(client)
    heard = asyncio.run(told_meanwhile())
    assert (heard[0], heard[-1]) == (("en", before), ("nl", before + 1))


def test_a_switch_writes_no_work(client: TestClient, settings: Settings) -> None:
    save(client, {"tags": ["harbour", "Picnics"], "style": "Baroque"})
    path = settings.data_dir / "catalog.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        for table in ("artworks", "missing_artworks", "artwork_entries"):
            for change in ("INSERT", "UPDATE", "DELETE"):
                connection.execute(
                    f"CREATE TRIGGER no_{change}_{table} BEFORE {change} ON {table}"
                    " BEGIN SELECT RAISE(ABORT, 'a work was written'); END"
                )
        connection.commit()

    speak(client, "nl")
    speak(client, "en")


def test_the_names_follow_the_file(client: TestClient, settings: Settings) -> None:
    """Whoever puts back their settings, or removes the file, gets what it says. A
    language that this Artwall does not have, as from a newer one, is English."""
    speak(client, "nl")
    path = settings.data_dir / FILE
    for content, chosen, tag in (
        (None, "en", "harbour"),
        ({"language": "nl"}, "nl", "haven"),
        ({"language": "fi"}, "en", "harbour"),
    ):
        path.unlink(missing_ok=True)
        if content:
            path.write_text(json.dumps(content), encoding="utf-8")
        with TestClient(create_app(settings)) as again:
            wait_for_initial_scan(again)
            assert language(again)["chosen"] == chosen
            assert tag in names(lists(again), "tags")


def test_when_the_choice_cannot_be_kept_nothing_changes(
    settings: Settings,
) -> None:
    app = create_app(settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        wait_for_initial_scan(client)
        before = snapshot(client)
        (settings.data_dir / "language.new").mkdir()

        response = client.put("/api/language", json={"language": "nl"})

        assert response.status_code == 500
        assert language(client)["chosen"] == "en"
        assert snapshot(client) == before


def start(client: TestClient, language: str, *, home_assistant: bool = False) -> Any:
    """Have Artwall start in a language that a page found."""
    response = client.post(
        "/api/language/start",
        json={"language": language, "because_of_home_assistant": home_assistant},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_the_first_page_that_finds_a_language_starts_artwall_in_it(
    client: TestClient,
) -> None:
    started = start(client, "nl")

    assert (started["chosen"], started["is_chosen"]) == ("nl", True)
    assert started["because_of_home_assistant"] is None
    assert "haven" in names(lists(client), "tags")
    # A second browser, which finds another one.
    assert start(client, "en", home_assistant=True) == started


def test_a_language_that_somebody_chose_stays(client: TestClient) -> None:
    speak(client, "en")
    assert start(client, "nl")["chosen"] == "en"


def test_that_home_assistant_was_the_reason_is_kept(
    client: TestClient, settings: Settings
) -> None:
    """Also while another one is chosen, for somebody who goes back to it."""
    assert start(client, "nl", home_assistant=True)["because_of_home_assistant"] == "nl"
    speak(client, "en")

    with TestClient(create_app(settings)) as again:
        assert language(again)["because_of_home_assistant"] == "nl"
        assert language(again)["chosen"] == "en"


def test_a_start_that_is_not_offered_is_refused(client: TestClient) -> None:
    response = client.post(
        "/api/language/start",
        json={"language": "fi", "because_of_home_assistant": False},
    )
    assert refused_fields(response) == {"language": told("language-not-offered")}
    assert language(client)["is_chosen"] is False
