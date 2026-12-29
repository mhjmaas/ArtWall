"""Listing the works of an artist that WikiArt knows, within its hourly limit."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.by_artist.listing import ArtistWorks, works_by
from artwall.lookup.exceptions import SourceSpentError
from artwall.lookup.sources.source import Source
from support.artist_requests import Ask
from support.fake_wikiart import BY_ARTIST, LOGIN, SEARCH, WikiArt, painting
from support.lookup_requests import NO_WIKIDATA


def sisleys(count: int) -> list[dict[str, object]]:
    return [
        painting(100 + number, f"Snow {number}", "Alfred Sisley", 1878)
        for number in range(count)
    ]


def test_it_lists_every_page_of_the_artist(
    ask: Ask, wikiart: WikiArt, signed_in: Source
) -> None:
    portrait = painting(1, "Alfred Sisley", "Pierre-Auguste Renoir", 1876)
    wikiart.paintings = [portrait, *sisleys(130)]

    found = ask(signed_in, "alfred sisley")

    assert (found.total, found.complete) == (130, True)
    assert {one.artist for one in found.results} == {"Alfred Sisley"}
    assert len({one.title for one in found.results}) == 130
    first = found.results[0]
    assert (first.title, first.year) == ("Snow 0", 1878)
    assert first.picture == f"{wikiart.base}/images/570100.jpg!Blog.jpg"
    # The rest of what WikiArt knows about it is asked for once it is chosen.
    assert first.details_id == "570100"
    assert wikiart.asked == ["login", "PaintingSearch", *["PaintingsByArtist"] * 3]


def test_a_list_is_used_again_after_a_restart(
    ask: Ask, wikiart: WikiArt, signed_in: Source
) -> None:
    wikiart.paintings = sisleys(70)
    first = ask(signed_in, "Alfred Sisley")

    assert ask(signed_in, "Alfred Sisley") == first
    assert len(wikiart.asked_for(BY_ARTIST)) == 2
    assert len(wikiart.asked_for(SEARCH)) == 1


def test_tasks_that_ask_for_the_same_artist_at_once_share_the_list(
    tmp_path: Path, wikiart: WikiArt, signed_in: Source
) -> None:
    """Else each would take its own share of the hour."""
    wikiart.paintings = sisleys(130)

    async def together() -> list[ArtistWorks]:
        courtesy = Courtesy(tmp_path, NO_WIKIDATA, wikiart.base)
        names = ("Alfred Sisley", "alfred sisley", "Alfred Sisley")
        return await asyncio.gather(
            *(works_by(signed_in, name, courtesy) for name in names)
        )

    found = asyncio.run(together())

    assert [one.total for one in found] == [130] * 3
    assert len(wikiart.asked_for(BY_ARTIST)) == 3


def test_an_unknown_artist_has_no_works(
    ask: Ask, wikiart: WikiArt, signed_in: Source
) -> None:
    wikiart.paintings = [painting(1, "Karl Hagemeister", "Lovis Corinth", 1900)]

    found = ask(signed_in, "Karl Hagemeister")

    assert (found.results, found.complete) == ((), True)
    assert wikiart.asked_for(BY_ARTIST) == []


def test_a_list_goes_on_where_the_hour_ended(
    ask: Ask, wikiart: WikiArt, signed_in: Source
) -> None:
    """Every page counts toward the hour, and none is asked for twice."""
    wikiart.paintings = sisleys(130)
    assert signed_in.limits
    few = replace(signed_in.limits, per_hour=3)  # Signing in, searching, a page.

    with pytest.raises(SourceSpentError):
        ask(replace(signed_in, limits=few), "Alfred Sisley")
    assert ask(signed_in, "Alfred Sisley").total == 130

    assert len(wikiart.asked_for(BY_ARTIST)) == 3
    assert len(wikiart.asked_for(LOGIN)) == 2


def test_a_next_page_that_is_no_token_ends_the_list_as_not_complete(
    ask: Ask, wikiart: WikiArt, signed_in: Source, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What WikiArt sends goes into an address, so only what a token has does."""
    wikiart.paintings = sisleys(70)
    answer = wikiart.answer

    def odd(path: str, query: dict[str, list[str]]) -> tuple[int, object]:
        status, found = answer(path, query)
        if path == BY_ARTIST:
            found["paginationToken"] = "1&id=someone-else"
        return status, found

    monkeypatch.setattr(wikiart, "answer", odd)

    found = ask(signed_in, "Alfred Sisley")

    assert (len(found.results), found.total, found.complete) == (60, None, False)
    assert len(wikiart.asked_for(BY_ARTIST)) == 1
