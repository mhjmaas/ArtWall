"""Setting web search up: checking a key or an address, keeping it, and never telling
the key."""

from __future__ import annotations

import json
import logging

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from support.client import ClientFactory
from support.fake_searxng import SearXNG, general
from support.fake_tavily import KEY, Tavily, tavily_page
from support.local_server import Reply
from support.lookup_requests import NOWHERE
from support.told_codes import refused_fields
from support.web_requests import WEB, connect, limit, try_out, web_search


def test_web_search_is_off_at_first_and_asks_nobody(
    client: TestClient, tavily: Tavily, settings: Settings
) -> None:
    found = web_search(client)
    assert found.pop("starts_again").endswith("-01")
    assert found == {
        "enabled": False,
        "engine": "tavily",
        "has_key": False,
        "key_refused": False,
        "address": "",
        "per_work": 3,
        "per_month": 900,
        "used_this_month": 0,
    }
    assert (tavily.checks, tavily.searches) == (0, [])
    assert not (settings.data_dir / "web_search.json").exists()


def test_a_key_that_works_is_kept_and_switches_web_search_on(
    client: TestClient, tavily: Tavily
) -> None:
    answer = connect(client, f" {KEY}\n")

    assert answer["result"] == "accepted"
    assert answer["web_search"] == web_search(client)
    assert (answer["web_search"]["has_key"], answer["web_search"]["enabled"]) == (
        True,
        True,
    )
    assert (tavily.checks, tavily.searches) == (1, [])
    assert answer["web_search"]["used_this_month"] == 0


def test_a_key_that_is_refused_changes_nothing(
    client: TestClient, tavily: Tavily
) -> None:
    assert connect(client, "tvly-wrong")["result"] == "refused"
    assert web_search(client)["has_key"] is False

    connect(client)
    assert connect(client, "tvly-wrong")["result"] == "refused"
    assert web_search(client)["enabled"] is True
    assert try_out(client)["works"] is True


def test_a_tavily_that_cannot_tell_does_not_refuse_the_key(
    client: TestClient, tavily: Tavily
) -> None:
    tavily.status = 500
    answer = connect(client)
    assert (answer["result"], answer["message"]) == (
        "unknown",
        told("tavily-has-problem"),
    )
    assert answer["web_search"]["has_key"] is False


def test_an_address_that_works_is_kept_without_counting(
    client: TestClient, searxng: SearXNG
) -> None:
    answer = connect(client, f" {searxng.base}/ ", "searxng")

    assert answer["result"] == "accepted"
    assert answer["web_search"]["address"] == searxng.base
    assert answer["web_search"]["per_month"] is None
    assert answer["web_search"]["used_this_month"] == 0
    assert searxng.words == ["art"]


@pytest.mark.parametrize(
    "reply",
    [
        Reply(403, b"<title>403 Forbidden</title>"),
        Reply(200, b"<title>A router</title>"),
        Reply(200, b'{"hello": "there"}'),
        Reply(200, b"[]"),
        Reply(404, b"Not found"),
        Reply(302, b"", (("Location", "http://127.0.0.1:9/"),)),
    ],
    ids=["no JSON", "a page", "other JSON", "a list", "not there", "leads on"],
)
def test_an_answer_that_is_not_that_of_searxng_is_told_apart(
    client: TestClient, searxng: SearXNG, reply: Reply
) -> None:
    searxng.reply = reply
    assert connect(client, searxng.base, "searxng")["result"] == "no-json"
    assert web_search(client)["address"] == ""


def test_an_address_where_nothing_answers_is_told_apart(
    client: TestClient, searxng: SearXNG
) -> None:
    assert connect(client, NOWHERE, "searxng")["result"] == "nothing-there"
    searxng.reply = Reply(503)
    assert connect(client, searxng.base, "searxng")["result"] == "unknown"


def test_the_service_in_use_stays_until_another_one_works(
    client: TestClient, searxng: SearXNG
) -> None:
    connect(client)
    limit(client, per_work=5, per_month=100)
    searxng.gives_json = False
    connect(client, searxng.base, "searxng")
    assert web_search(client)["engine"] == "tavily"
    assert web_search(client)["enabled"] is True

    searxng.gives_json = True
    connect(client, searxng.base, "searxng")
    after = web_search(client)
    assert (after["engine"], after["has_key"]) == ("searxng", False)
    assert (after["per_work"], after["per_month"]) == (5, None)


@pytest.mark.parametrize(
    ("engine", "credential", "problem"),
    [
        ("tavily", "", told("key-not-accepted")),
        ("tavily", "with space", told("key-not-accepted")),
        ("tavily", None, told("key-not-accepted")),
        ("searxng", "", told("searxng-address-not-complete")),
        ("searxng", "192.168.1.20:8080", told("searxng-address-not-complete")),
        ("searxng", "ftp://192.168.1.20", told("searxng-address-not-complete")),
        (
            "searxng",
            "http://me:secret@192.168.1.20",
            told("searxng-address-has-password"),
        ),
        (
            "searxng",
            "http://192.168.1.20/search?q=art",
            told("searxng-address-has-more"),
        ),
    ],
)
def test_what_cannot_be_a_key_or_an_address_is_refused(
    client: TestClient, engine: str, credential: str | None, problem: ToldCode
) -> None:
    given = {"engine": engine, "credential": credential}
    response = client.put(f"{WEB}/connection", json=given)
    assert refused_fields(response) == {"credential": problem}


def test_switching_needs_a_key_or_an_address(client: TestClient) -> None:
    refused = client.put(f"{WEB}/enabled", json={"enabled": True})
    assert refused.status_code == 409
    assert refused.json()["detail"] == told("web-search-not-set-up")
    connect(client)
    off = client.put(f"{WEB}/enabled", json={"enabled": False})
    assert (off.json()["enabled"], off.json()["has_key"]) == (False, True)
    on = client.put(f"{WEB}/enabled", json={"enabled": True})
    assert on.json()["enabled"] is True


def test_removing_the_key_switches_web_search_off(client: TestClient) -> None:
    connect(client)
    removed = client.delete(f"{WEB}/connection").json()
    assert (removed["has_key"], removed["enabled"]) == (False, False)
    assert client.post(f"{WEB}/test", json={"words": "art"}).status_code == 409


def test_settings_outlive_a_restart(client_factory: ClientFactory) -> None:
    with client_factory() as client:
        connect(client)
        limit(client, per_work=10, per_month=None)
        before = web_search(client)
    with client_factory() as client:
        assert web_search(client) == before


@pytest.mark.parametrize(
    ("limits", "field", "most"),
    [
        ({"per_work": 0, "per_month": 900}, "per_work", 10),
        ({"per_work": 11, "per_month": 900}, "per_work", 10),
        ({"per_work": None, "per_month": 900}, "per_work", 10),
        ({"per_work": True, "per_month": 900}, "per_work", 10),
        ({"per_work": 3, "per_month": 0}, "per_month", 1_000_000),
        ({"per_work": 3, "per_month": "many"}, "per_month", 1_000_000),
    ],
)
def test_limits_have_to_be_whole_numbers(
    client: TestClient, limits: dict[str, object], field: str, most: int
) -> None:
    response = client.put(f"{WEB}/limits", json=limits)
    assert refused_fields(response) == {
        field: told("whole-number-not-accepted", most=most)
    }


def test_an_unreadable_file_is_told_and_left_as_it_is(
    client: TestClient, settings: Settings
) -> None:
    file = settings.data_dir / "web_search.json"
    file.write_text(f'{{"key": "{KEY}", "per_work": "x"}}')
    response = client.get(WEB)
    assert response.status_code == 500
    assert response.json()["detail"] == told(
        "web-search-unreadable", file="web_search.json"
    )
    assert KEY not in response.text
    assert KEY in file.read_text()


def test_the_key_is_never_told(
    client: TestClient,
    tavily: Tavily,
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Not in an answer, an error, a log, or what is kept of Tavily's answers."""
    caplog.set_level(logging.DEBUG)
    tavily.repeats_key = True
    tavily.pages = [tavily_page("https://artvee.com/1", "Die Welle", f"By {KEY}")]
    said = [json.dumps(connect(client)), json.dumps(try_out(client))]
    library = client.app.state.curator.library  # type: ignore[attr-defined]

    class Always:
        def take(self, per_work: int) -> None: ...
        def give_back(self) -> None: ...

    portal = client.portal
    assert portal is not None
    said.append(repr(portal.call(library.web.search, "die welle", Always())))
    said.append(repr(library.web.settings.get()))
    tavily.status = 500
    said.append(json.dumps(try_out(client, "other")))
    tavily.refuses = True
    said.append(json.dumps(try_out(client, "other")))
    said.append(json.dumps(web_search(client)))
    kept = list((settings.data_dir / "source-answers").glob("*.json"))
    assert kept
    said += [one.read_text() for one in kept]
    said.append((settings.data_dir / "web_searches.json").read_text())
    said.append(caplog.text)
    assert all(KEY not in one for one in said)


def test_a_test_tells_the_first_page_and_counts(
    client: TestClient, tavily: Tavily
) -> None:
    connect(client)
    nothing = try_out(client)
    assert nothing["message"] == told("web-search-found-nothing", words="die welle")
    tavily.pages = [
        tavily_page("https://www.art.salon/1", "Die <b>Welle</b> by Karl Hagemeister")
    ]
    found = try_out(client)
    assert found["message"] == told(
        "web-search-works", title="Die Welle by Karl Hagemeister", site="art.salon"
    )
    assert found["web_search"]["used_this_month"] == 2


def test_a_searxng_whose_search_engines_are_silent_says_so(
    client: TestClient, searxng: SearXNG
) -> None:
    connect(client, searxng.base, "searxng")
    searxng.unresponsive = [["google", "CAPTCHA"]]
    found = try_out(client)
    assert (found["works"], found["first"]) == (False, None)
    assert found["message"] == told("search-engines-silent")

    searxng.general = [general("https://art.salon/1", "Die Welle")]
    assert try_out(client)["works"] is True
