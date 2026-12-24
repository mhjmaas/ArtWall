"""Searching the web for the artist and the title: what the Curator hears when it left
out the artist, although Artwall knows who it is."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.advice import ADVICE
from support.curating import curated, edit
from support.fake_tavily import Tavily, tavily_page
from support.scripted_model import Script
from support.web_curating import ARTIST, SEARCH_SOURCES, searching_web
from support.web_requests import limit

WITHOUT = ADVICE["web without artist"]
WORDS = f"{ARTIST} Die Welle"


@pytest.fixture(autouse=True)
def a_page(tavily: Tavily) -> None:
    """A page that does not show the work."""
    tavily.pages.append(tavily_page("https://blog.example/1", "A blog", "The sea."))


def answers(
    client: TestClient, scripts: list[Script], work: str, *words: str
) -> list[dict[str, Any]]:
    """Return what the searches of the web for these words answer."""
    turns = [searching_web(work, one) for one in words]
    script = Script([SEARCH_SOURCES, *turns])
    scripts.append(script)
    curated(client, work)
    return script.answers[1:]


def test_it_hears_the_words_with_the_artist(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    edit(client, welle, {"artist": ARTIST})
    [first, second, third] = answers(
        client, scripts, welle, "big wave oil painting", WORDS, "wave at a beach"
    )
    assert (first["next"], first["words_with_artist"]) == (WITHOUT, WORDS)
    assert first["artist"] == ARTIST
    assert len(first["leads"]) == 1
    # Once is enough, whatever it searches for after that.
    for answer in (second, third):
        assert answer["next"] == ADVICE["leads"]
        assert "words_with_artist" not in answer


@pytest.mark.parametrize("words", ["hagemeister waves", "Wellen, K. Hagemeister 1915"])
def test_a_part_of_the_name_is_enough(
    client: TestClient, scripts: list[Script], welle: str, words: str
) -> None:
    edit(client, welle, {"artist": ARTIST})
    [answer] = answers(client, scripts, welle, words)
    assert answer["next"] == ADVICE["leads"]


def test_without_an_artist_there_is_nothing_to_add(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    [answer] = answers(client, scripts, welle, "big wave oil painting")
    assert answer["next"] == ADVICE["leads"]


@pytest.mark.usefixtures("artvee")
def test_a_work_that_is_recognized_needs_no_other_words(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    edit(client, welle, {"artist": ARTIST})
    [answer] = answers(client, scripts, welle, "big wave oil painting")
    assert answer["next"] == ADVICE["leads"]


def test_it_is_not_told_to_search_when_no_search_is_left(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    limit(client, per_work=1)
    edit(client, welle, {"artist": ARTIST})
    [answer] = answers(client, scripts, welle, "big wave oil painting")
    assert (answer["searches_left"], answer["next"]) == (0, ADVICE["leads"])


def test_it_hears_so_too_when_only_the_web_is_on(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    edit(client, welle, {"artist": ARTIST})
    for source in client.get("/api/sources").json()["sources"]:
        off = {"enabled": False}
        client.put(f"/api/sources/{source['id']}/enabled", json=off)
    script = Script([searching_web(welle, "big wave oil painting")])
    scripts.append(script)
    curated(client, welle)
    assert script.answers[0]["words_with_artist"] == WORDS
