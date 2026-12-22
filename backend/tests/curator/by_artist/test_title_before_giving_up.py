"""Before "no clear match" is kept, Artwall searches the title without the artist, when
nobody did, in one round with asking the silent sources again."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from artwall.curator.tools import asking_again
from support.asking_again import DOWN, SNOW, STILL_SILENT, told_again
from support.by_artist import (
    ARTIST,
    RIGHT,
    SEARCHED_TITLE,
    listing,
    looking,
    looking_at_new,
    saving_listed,
    searching_like,
)
from support.curating import curated, details, edit, saving, searching
from support.fake_source import NOTHING, Answer, InTurns, Museum
from support.fake_wikiart import SEARCH, WikiArt
from support.fake_wikidata import Wikidata
from support.scripted_model import Script
from support.title_search import hang, searches
from support.wikiart_requests import give_keys

WITHOUT_ANY: dict[str, Any] = {"style": None, "tags": None}


def test_a_title_that_nobody_searched_is_searched_before_giving_up(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, SEARCHED_TITLE, RIGHT)
    script = Script(
        [
            searching("Sisley"),
            saving(winter),
            looking_at_new(winter),
            looking_at_new(winter, save=True),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    # The engraver is another artist, so it is told and not refused.
    answer = script.answers[1]
    assert "saved" in answer
    assert answer["title_search"]["words"] == SEARCHED_TITLE
    assert "leave it at what you saved" in answer["title_search"]["next"]
    [found] = answer["title_search"]["sources"][0]["results"]
    assert found["same_picture"] is True
    assert details(client, winter)["artist"] == "Robert Havell"


def test_it_is_searched_once_and_nothing_new_is_not_told(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    script = Script([saving(winter), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    assert searches(wikidata) == [SEARCHED_TITLE]
    assert [list(one) for one in script.answers] == [["saved"], ["saved"]]
    steps = details(client, winter)["curator_steps"]
    assert f"Searched Wikidata for “{SEARCHED_TITLE}”" in steps


def test_a_title_that_was_compared_already_is_not_searched_again(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    scripts.append(Script([searching_like(winter), saving(winter)]))

    curated(client, winter)

    assert searches(wikidata) == [SEARCHED_TITLE]


def test_a_recognized_work_a_match_or_other_choices_need_no_search(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    scripts.append(Script([listing(like=winter), saving(winter), saving(winter)]))
    curated(client, winter)
    scripts.append(Script([listing(), looking(winter), saving_listed(winter)]))
    curated(client, winter)
    scripts.append(Script([saving(winter)]))
    curated(client, winter, chosen(["style", "tags"], again=True))

    assert SEARCHED_TITLE not in searches(wikidata)


def test_a_work_without_a_title_needs_no_search(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    edit(client, winter, {"title": ARTIST, "artist": ARTIST})
    scripts.append(Script([saving(winter)]))

    curated(client, winter)

    assert searches(wikidata) == []


@pytest.mark.parametrize("ends", ["SECONDS_TO_DECIDE", "REQUESTS_TO_DECIDE"])
def test_near_the_end_of_the_task_nothing_is_searched_or_refused(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
    ends: str,
) -> None:
    """A task that reaches a limit saves nothing at all."""
    monkeypatch.setattr(asking_again, ends, 10_000)
    script = Script([saving(winter, **WITHOUT_ANY)])
    scripts.append(script)
    curated(client, winter)
    assert "saved" in script.answers[0]
    assert searches(wikidata) == []

    recognizing = Script([listing(like=winter), saving(winter)])
    scripts.append(recognizing)
    curated(client, winter)

    assert "saved" in recognizing.answers[1]
    assert "gave no reason" in details(client, winter)["curators_notes"]


def test_wikiart_is_not_asked_for_the_title(
    client: TestClient, scripts: list[Script], winter: str, wikiart: WikiArt
) -> None:
    give_keys(client)
    scripts.append(Script([saving(winter)]))

    curated(client, winter)

    assert wikiart.asked_for(SEARCH) == []


def test_silent_sources_and_the_title_are_asked_in_one_round(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    other = {**SNOW, "id": 8, "title": "Winter Landscape at Marly", "image_id": "x"}
    museum_only.answers["/search"] = InTurns(
        [
            DOWN,
            Answer({"data": [{**other, "title": "Cold"}]}),
            Answer({"data": [other]}),
        ]
    )
    script = Script([searching("Sisley cold"), saving(winter), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    first, second = script.answers[1:]
    assert told_again(script)["found"][0]["searched_for"] == "Sisley cold"
    [new] = first["title_search"]["sources"][0]["results"]
    assert new["title"] == "Winter Landscape at Marly"
    assert list(second) == ["saved"]
    assert museum_only.paths.count("/search") == 3


def test_a_source_that_is_silent_for_the_title_is_named_and_not_asked_again(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([Answer(NOTHING), DOWN])
    script = Script([searching("Sisley cold"), saving(winter), saving(winter)])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[1]["still_silent"]["sources"] == ["Museum"]
    assert details(client, winter)["curators_notes"] == f"Nothing clear. {STILL_SILENT}"
    assert museum_only.paths.count("/search") == 2


def test_a_source_that_stays_silent_is_not_asked_for_the_title_as_well(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    scripts.append(Script([searching("Sisley cold"), saving(winter)]))

    curated(client, winter)

    assert museum_only.paths.count("/search") == 2
