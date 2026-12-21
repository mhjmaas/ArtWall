"""The user's keys of WikiArt: checking, keeping, and never telling them, and signing
in with them once for all requests."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.client import ClientFactory
from support.fake_wikiart import ACCESS, LOGIN, SEARCH, SECRET, WikiArt
from support.lookup_requests import listed
from support.wikiart_requests import CODES, ask_wikiart, give_keys


def test_keys_that_work_are_kept_and_switch_wikiart_on(
    client: TestClient, wikiart: WikiArt
) -> None:
    answer = give_keys(client, f" {ACCESS} ", f"{SECRET}\n")

    assert answer["result"] == "accepted"
    assert (answer["source"]["has_key"], answer["source"]["enabled"]) == (True, True)
    assert listed(client)["wikiart"] == answer["source"]
    ask_wikiart(client, "yellow cow")
    assert len(wikiart.sessions) == 1


def test_keys_that_are_refused_change_nothing(
    client: TestClient, wikiart: WikiArt
) -> None:
    assert give_keys(client, "wrong", SECRET)["result"] == "refused"
    assert listed(client)["wikiart"]["has_key"] is False

    give_keys(client)
    assert give_keys(client, "wrong", SECRET)["result"] == "refused"
    assert listed(client)["wikiart"]["has_key"] is True
    assert ask_wikiart(client, "yellow cow")


def test_a_wikiart_that_cannot_tell_does_not_refuse_the_keys(
    client: TestClient, wikiart: WikiArt
) -> None:
    """It answers with the same status to wrong keys as to its own faults."""
    wikiart.broken.add(LOGIN)
    answer = give_keys(client)
    assert (answer["result"], answer["message"]) == (
        "unknown",
        "WikiArt could not be reached. Try again later.",
    )
    assert listed(client)["wikiart"]["has_key"] is False


@pytest.mark.parametrize("code", ["", "  ", "with space", None])
def test_both_keys_have_to_be_usable(client: TestClient, code: str | None) -> None:
    response = client.put(CODES, json={"access_code": ACCESS, "secret_code": code})
    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert problem["loc"][-1] == "secret_code"


def test_removing_the_keys_switches_wikiart_off(client: TestClient) -> None:
    give_keys(client)
    response = client.delete(CODES)
    assert response.status_code == 200
    assert (response.json()["has_key"], response.json()["enabled"]) == (False, False)
    assert listed(client)["wikiart"] == response.json()


def test_keys_and_settings_outlive_a_restart(
    client_factory: ClientFactory, wikiart: WikiArt
) -> None:
    with client_factory() as client:
        give_keys(client)
    with client_factory() as client:
        assert listed(client)["wikiart"]["enabled"] is True
        ask_wikiart(client, "yellow cow")
    assert len(wikiart.sessions) == 2


def test_requests_that_start_together_share_one_session(
    client_factory: ClientFactory, wikiart: WikiArt
) -> None:
    with client_factory() as client:
        give_keys(client)
    wikiart.slow_login = 0.2
    with client_factory() as client, ThreadPoolExecutor(4) as pool:
        words = ["yellow cow", "red cow", "port", "cows"]
        assert all(pool.map(lambda one: ask_wikiart(client, one), words))
    assert len(wikiart.sessions) == 2  # One for checking the keys.


def test_a_session_that_ended_is_replaced(client: TestClient, wikiart: WikiArt) -> None:
    give_keys(client)
    ask_wikiart(client, "port")
    wikiart.valid.clear()
    assert ask_wikiart(client, "yellow cow")
    assert len(wikiart.sessions) == 2


def test_a_wikiart_that_refuses_everything_does_not_take_all_sign_ins(
    client: TestClient, wikiart: WikiArt
) -> None:
    """A new session that is refused as well is not what is wrong, and neither are
    the keys, with which Artwall just signed in."""
    give_keys(client)
    ask_wikiart(client, "port")
    wikiart.gives_dead_sessions = True
    wikiart.valid.clear()
    for words in ("yellow cow", "red cow", "cows"):
        response = client.post("/api/sources/wikiart/search", json={"words": words})
        assert response.status_code == 502
        assert response.json()["detail"] == (
            "WikiArt refused to answer. Try again later."
        )
    assert len(wikiart.asked_for(LOGIN)) == 2


def test_a_firewall_does_not_refuse_the_keys(
    client: TestClient, wikiart: WikiArt
) -> None:
    wikiart.blocks_all = True
    answer = give_keys(client)
    assert answer["result"] == "unknown"
    assert answer["message"] == "WikiArt could not be reached. Try again later."


def test_keys_that_stop_working_are_told_and_not_tried_for_every_search(
    client_factory: ClientFactory, wikiart: WikiArt
) -> None:
    with client_factory() as client:
        give_keys(client)
    wikiart.refuses_all = True
    with client_factory() as client:
        for words in ("yellow cow", "port"):
            response = client.post("/api/sources/wikiart/search", json={"words": words})
            assert response.status_code == 502
            assert response.json()["detail"].startswith("WikiArt does not accept")
    assert len(wikiart.asked_for(LOGIN)) == 2


@pytest.fixture
def told(caplog: pytest.LogCaptureFixture) -> Iterator[list[str]]:
    """Whatever is told anywhere, which must not have a key or a session."""
    caplog.set_level(logging.DEBUG)
    texts: list[str] = []
    yield texts
    texts.append(caplog.text)
    for text in texts:
        for secret in (ACCESS, SECRET, "session-key-"):
            assert secret not in text
            assert quote(secret, safe="") not in text


def test_keys_and_session_are_never_told(
    client: TestClient, wikiart: WikiArt, settings: Settings, told: list[str]
) -> None:
    """Not in an answer, an error, a log, or what is kept of WikiArt's answers."""
    told.append(json.dumps(give_keys(client, ACCESS, "wrong")))
    told.append(json.dumps(give_keys(client)))
    wikiart.repeats_keys = True
    told.append(json.dumps(ask_wikiart(client, "yellow cow")))
    told.append(client.get("/api/sources").text)
    wikiart.broken.add(SEARCH)
    failed = client.post("/api/sources/wikiart/search", json={"words": "port"})
    assert failed.status_code == 502
    told.append(failed.text)
    kept = list((settings.data_dir / "source-answers").glob("*.json"))
    assert kept
    told.extend(path.read_text() for path in kept)
