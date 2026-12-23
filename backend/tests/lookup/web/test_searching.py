"""Searching the web for the Curator with both services: what is counted, what is
kept, and what is left when many search at once."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from artwall.lookup.web.exceptions import (
    CreditsSpentError,
    KeyRefusedError,
    MonthSpentError,
    NotNowError,
    SwitchedOffError,
)
from artwall.lookup.web.search import WebSearch
from support.client import ClientFactory
from support.fake_searxng import SearXNG
from support.fake_tavily import KEY, Tavily, tavily_page
from support.web_requests import WEB, connect, limit, web_search
from support.web_searching import Counted, run, search, used

ARTVEE = "https://artvee.com/dl/die-welle/"
PICTURE = "https://mdl.artvee.com/die-welle.jpg"


def test_an_answer_that_was_kept_costs_nothing(
    client_factory: ClientFactory, tavily: Tavily
) -> None:
    tavily.pages = [tavily_page(ARTVEE, "Die Welle", "Text")]
    own = Counted()
    with client_factory() as client:
        web = client.app.state.curator.library.web  # type: ignore[attr-defined]
        connect(client)
        first = search(client, web, "Die Welle", own)
        assert search(client, web, " die  welle ", own) == first
    with client_factory() as client:
        web = client.app.state.curator.library.web  # type: ignore[attr-defined]
        assert search(client, web, "Die Welle", own) == first
        assert used(client) == 1
    assert (own.taken, len(tavily.searches)) == (1, 1)


def test_the_same_search_at_the_same_time_is_asked_once(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.slow = 0.05

    async def both() -> None:
        await asyncio.gather(*(web.search("Die Welle", Counted()) for _ in range(4)))

    run(client, both)
    assert len(tavily.searches) == 1


def test_many_searches_at_once_cannot_take_more_than_the_month_has(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    limit(client, per_month=3)
    own = Counted()

    async def many() -> list[object]:
        asked = (web.search(f"Work {number}", own) for number in range(6))
        return list(await asyncio.gather(*asked, return_exceptions=True))

    came = run(client, many)

    assert sum(isinstance(one, MonthSpentError) for one in came) == 3
    assert (len(tavily.searches), used(client), own.taken) == (3, 3, 3)
    assert web.state() == "spent"


def test_a_search_that_never_reached_the_service_is_taken_off_again(
    client: TestClient, web: WebSearch, searxng: SearXNG
) -> None:
    connect(client, searxng.base, "searxng")
    gone = "http://127.0.0.1:9"
    web.settings.change(lambda now: now.connected_to("searxng", gone))
    own = Counted()
    with pytest.raises(NotNowError):
        search(client, web, "Die Welle", own)
    assert (own.taken, used(client)) == (0, 0)


def test_a_search_that_is_given_up_before_its_turn_is_taken_off_again(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.slow = 0.3

    async def give_up() -> None:
        first = asyncio.create_task(web.search("First", Counted()))
        await asyncio.sleep(0.05)
        second = asyncio.create_task(web.search("Second", Counted()))
        await asyncio.sleep(0.05)
        second.cancel()
        await asyncio.gather(first, second, return_exceptions=True)

    run(client, give_up)
    assert (tavily.words, used(client)) == (["First"], 1)


def test_one_that_failed_after_reaching_the_service_counts(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.status = 500
    with pytest.raises(NotNowError):
        search(client, web, "Die Welle")
    assert used(client) == 1
    tavily.status = None
    search(client, web, "Die Welle")
    assert used(client) == 2


@pytest.mark.parametrize("status", [432, 433])
def test_tavily_can_say_that_its_credits_are_used_up(
    client: TestClient, web: WebSearch, tavily: Tavily, status: int
) -> None:
    connect(client)
    tavily.status = status
    with pytest.raises(MonthSpentError):
        search(client, web, "Die Welle")
    tavily.status = None
    with pytest.raises(MonthSpentError):
        search(client, web, "Die Welle")
    assert (web.state(), len(tavily.searches)) == ("spent", 1)

    connect(client)  # The same key has no more than before.
    assert web.state() == "spent"
    limit(client, per_month=901)
    assert web.state() == "ready"


def test_another_key_ends_that_the_credits_are_used_up(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    web.count.nothing_left("tavily")
    client.delete(f"{WEB}/connection")
    connect(client)
    assert web.state() == "ready"


def test_a_key_that_is_refused_later_is_told_and_not_tried_for_every_work(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.refuses = True
    for words in ("Die Welle", "La Rochelle"):
        with pytest.raises(KeyRefusedError) as refused:
            search(client, web, words)
        assert KEY not in str(refused.value)
    assert web_search(client)["key_refused"] is True
    assert (len(tavily.searches), used(client)) == (1, 1)

    tavily.refuses = False
    connect(client)
    assert web_search(client)["key_refused"] is False


def test_nothing_is_searched_while_it_is_off(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    client.put(f"{WEB}/enabled", json={"enabled": False})
    with pytest.raises(SwitchedOffError, match="Web search was switched off."):
        search(client, web, "Die Welle")
    assert (web.state(), tavily.searches) == ("off", [])


def test_an_old_key_does_not_use_up_the_month_of_a_new_one(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    tavily.status, tavily.slow = 432, 0.2

    async def change_meanwhile() -> None:
        asking = asyncio.create_task(web.search("Die Welle", Counted()))
        await asyncio.sleep(0.05)
        web.settings.change(lambda now: now.connected_to("tavily", "tvly-another"))
        with pytest.raises(CreditsSpentError):
            await asking

    run(client, change_meanwhile)
    assert web.state() == "ready"


def test_a_first_limit_ends_that_the_credits_are_used_up(
    client: TestClient, web: WebSearch, tavily: Tavily
) -> None:
    connect(client)
    limit(client, per_month=None)
    web.count.nothing_left("tavily")
    limit(client, per_work=4, per_month=None)
    assert web.state() == "spent"
    limit(client, per_month=5_000)
    assert web.state() == "ready"
