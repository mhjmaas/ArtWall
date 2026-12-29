"""While the rest of a curated work is translated, nothing else begins with that work,
whatever a user does with it meanwhile, also when two works go at once."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.app import create_app
from artwall.core.config import Settings
from support.after_curating import curate, curating, is_curated
from support.client import rescan
from support.curating import choosing_each, details, edit, ended, start, statuses
from support.curating_in_dutch import DUTCH_NOTES, SIGNAC
from support.curator_runs import artwork_id, mark_folders
from support.language_requests import speak
from support.queue_requests import queue_status, queue_until
from support.scripted_model import Script
from support.translating_works import BESCHRIJVING
from support.translating_works import saving as translating
from support.work_texts import described

Scripts = list[Script | Model]
SECOND = "Dit zijn de notities van de tweede keer, en daar staat iets anders in."


@pytest.fixture
def rest(client: TestClient, scripts: Scripts, signac: str) -> Script:
    """What the model is held at, for a work that is curated already."""
    change = {"address": "http://model.example/v1", "model": "fake", "at_once": 2}
    client.put("/api/curator/model", json=change).raise_for_status()
    speak(client, "nl")
    held = Script([translating(description=BESCHRIJVING)], hold_before=0)
    scripts += [curating(), held]
    start(client, signac)
    assert held.held.wait(10)
    return held


def curate_these(client: TestClient) -> None:
    """Have the Signac on the wall curated again."""
    asked: dict[str, Any] = {"parts": ["style"], "again": True, "checked": True}
    answer = client.post(
        "/api/curator/queue/selection", params={"q": "Rochelle"}, json=asked
    )
    assert (answer.status_code, answer.json()["added"]) == (200, 1), answer.text


def nothing_starts(script: Script) -> None:
    """Look a while whether a work begins."""
    time.sleep(0.3)
    assert script.requests == []


def test_curating_it_again_waits_for_the_rest(
    client: TestClient, scripts: Scripts, signac: str, rest: Script
) -> None:
    second = choosing_each(notes=SECOND)
    scripts.append(second)

    curate_these(client)

    nothing_starts(second)
    now = queue_status(client)
    assert [one["id"] for one in now["busy"]] == [signac]
    assert now["counts"]["waiting"] == 1
    rest.gate.set()
    queue_until(client, lambda now: not now["busy"] and not now["counts"]["waiting"])
    assert details(client, signac)["curators_notes"] == SECOND
    assert statuses(client)[signac]["ended"]["result"] != "failed"
    assert described(client, SIGNAC)["nl"] == BESCHRIJVING
    # Its pace goes on too.
    scripts.append(choosing_each(notes=DUTCH_NOTES))
    curate(client, artwork_id(client, "Die Welle.jpg"))


def test_hiding_it_and_taking_that_back_does_not_begin_it_twice(
    client: TestClient, scripts: Scripts, signac: str, rest: Script
) -> None:
    edit(client, signac, {"kind": "other"})
    edit(client, signac, {"kind": "art"})
    second = choosing_each(notes=SECOND)
    scripts.append(second)

    curate_these(client)

    nothing_starts(second)
    rest.gate.set()
    queue_until(client, lambda now: not now["busy"] and not now["counts"]["waiting"])
    assert details(client, signac)["curators_notes"] == SECOND


def test_stopping_translations_leaves_it_to_its_end(
    client: TestClient, scripts: Scripts, signac: str, rest: Script
) -> None:
    client.delete("/api/translations").raise_for_status()
    second = choosing_each(notes=SECOND)
    scripts.append(second)
    curate_these(client)

    nothing_starts(second)
    rest.gate.set()
    queue_until(client, lambda now: not now["busy"] and not now["counts"]["waiting"])
    assert details(client, signac)["curators_notes"] == SECOND


@pytest.mark.parametrize("how", ["deleted", "gone"])
def test_a_work_that_is_removed_is_only_let_go_of(
    client: TestClient,
    scripts: Scripts,
    settings: Settings,
    signac: str,
    rest: Script,
    how: str,
) -> None:
    if how == "deleted":
        work = details(client, signac)
        confirmed = {"sha256": work["sha256"], "places": [SIGNAC]}
        address = f"/api/art/{quote(signac, safe='')}"
        client.request("DELETE", address, json=confirmed).raise_for_status()
    else:
        (Path(settings.art_root) / SIGNAC).unlink()
        rescan(client)

    rest.gate.set()

    queue_until(client, lambda now: not now["busy"])
    scripts.append(choosing_each(notes=DUTCH_NOTES))
    curate(client, artwork_id(client, "Die Welle.jpg"))
    assert queue_status(client)["busy"] == []


def test_a_file_that_changes_does_not_make_it_another_work(
    client: TestClient, scripts: Scripts, settings: Settings, rest: Script
) -> None:
    """It has another ID then."""
    path = Path(settings.art_root) / SIGNAC
    path.write_bytes(path.read_bytes() + b" ")
    rescan(client)
    second = choosing_each(notes=SECOND)
    scripts.append(second)

    curate_these(client)

    nothing_starts(second)
    rest.gate.set()
    queue_until(client, lambda now: not now["busy"] and not now["counts"]["waiting"])
    assert len(second.requests) > 0


def test_after_a_restart_it_is_not_curated_again(
    client: TestClient, settings: Settings, signac: str, rest: Script
) -> None:
    assert is_curated(client, signac)

    with TestClient(create_app(settings)) as other:
        mark_folders(other)
        now = queue_status(other)
        assert (now["counts"]["waiting"], now["busy"]) == (0, [])
        assert is_curated(other, signac)
    rest.gate.set()
    ended(client, signac)
