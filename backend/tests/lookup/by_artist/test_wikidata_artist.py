"""Listing the works of an artist that Wikidata knows."""

from __future__ import annotations

from pathlib import Path

import pytest

from artwall.lookup.by_artist import wikidata as wikidata_list
from artwall.lookup.exceptions import SourceError
from artwall.lookup.sources.source import WIKIDATA
from support.artist_requests import Ask
from support.fake_wikidata import (
    HUMAN,
    PRINT,
    Wikidata,
    item_id,
    name,
    text_value,
    time_value,
    work,
)

SISLEY = "Q175130"
RENOIR = "Q39931"


def sisleys(count: int) -> dict[str, dict[str, object]]:
    return {
        f"Q{9_000 + number}": work(
            {"en": f"Snow {number}"},
            P170=[item_id(SISLEY)],
            P571=[time_value("+1878-00-00T00:00:00Z")],
            P135=[item_id("Q40415")],
            P136=[item_id("Q191163")],
            P18=[text_value(f"Snow {number}.jpg")],
        )
        for number in range(count)
    }


def with_sisley(wikidata: Wikidata, count: int = 2) -> None:
    wikidata.items = {
        # A portrait of him, which has the same name.
        "Q64223621": work({"en": "Alfred Sisley"}, P170=[item_id(RENOIR)]),
        SISLEY: name("Alfred Sisley"),
        RENOIR: name("Pierre-Auguste Renoir"),
        "Q40415": name("Impressionism"),
        "Q191163": name("landscape art"),
        **sisleys(count),
    }


def test_it_lists_the_works_of_the_artist_with_that_name(
    ask: Ask, wikidata: Wikidata
) -> None:
    with_sisley(wikidata)

    found = ask(WIKIDATA, "alfred  sisley")

    assert (found.total, found.complete) == (2, True)
    [first, second] = found.results
    assert (first.title, second.title) == ("Snow 0", "Snow 1")
    assert (first.artist, first.year) == ("Alfred Sisley", 1878)
    assert (first.style, first.tags) == ("Impressionism", ("landscape art",))
    assert first.picture and first.picture.endswith("Snow%200.jpg?width=500")
    assert first.link == f"{wikidata.base}/wiki/Q9000"


def test_the_works_and_the_artist_have_their_names_in_every_language(
    ask: Ask, wikidata: Wikidata
) -> None:
    """With the requests that the list takes anyway."""
    with_sisley(wikidata, 1)
    wikidata.items["Q9000"]["labels"]["nl"] = {"language": "nl", "value": "Sneeuw"}
    wikidata.items[SISLEY] = name("Alfred Sisley", nl="Fred Sisley")

    [found] = ask(WIKIDATA, "alfred sisley").results

    assert found.titles == {"en": "Snow 0", "nl": "Sneeuw"}
    assert found.artist_id == SISLEY
    assert found.artist_names == {"en": "Alfred Sisley", "nl": "Fred Sisley"}
    assert wikidata.actions == [
        "wbsearchentities",
        *("query", "query"),
        *("wbgetentities", "wbgetentities"),
    ]


def test_it_goes_through_every_page(ask: Ask, wikidata: Wikidata) -> None:
    with_sisley(wikidata, 520)

    found = ask(WIKIDATA, "Alfred Sisley")

    assert (found.total, found.complete) == (520, True)
    assert len({one.title for one in found.results}) == 520
    # One for the portrait with his name, which is no artist, and two pages.
    assert wikidata.actions.count("query") == 3


def test_it_asks_again_while_the_search_is_too_busy(
    ask: Ask, wikidata: Wikidata, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Wikidata's search is, every now and then, for a few seconds."""
    monkeypatch.setattr(wikidata_list, "BUSY_SECONDS", (0.01, 0.01, 0.01))
    with_sisley(wikidata)
    wikidata.busy_searches = 2

    assert ask(WIKIDATA, "Alfred Sisley").total == 2


def test_it_gives_up_on_a_search_that_stays_too_busy(
    ask: Ask, wikidata: Wikidata, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wikidata_list, "BUSY_SECONDS", (0.01, 0.01, 0.01))
    with_sisley(wikidata)
    wikidata.busy_searches = 100

    with pytest.raises(SourceError, match="Wikidata did not answer as expected"):
        ask(WIKIDATA, "Alfred Sisley")
    assert wikidata.actions.count("query") == 4


def test_an_artist_is_found_by_another_name(ask: Ask, wikidata: Wikidata) -> None:
    with_sisley(wikidata)
    wikidata.items[SISLEY]["aliases"] = ["Sisley"]

    found = ask(WIKIDATA, "Sisley")

    assert [one.artist for one in found.results] == ["Alfred Sisley"] * 2


def test_an_unknown_artist_has_no_works(ask: Ask, wikidata: Wikidata) -> None:
    with_sisley(wikidata)

    found = ask(WIKIDATA, "Alfred")

    assert (found.results, found.total, found.complete) == ((), 0, True)


def test_only_kinds_of_art_are_listed(ask: Ask, wikidata: Wikidata) -> None:
    with_sisley(wikidata, 1)
    by_him = [item_id(SISLEY)]
    wikidata.items["Q8000"] = work({"en": "A print"}, kind=PRINT, P170=by_him)
    wikidata.items["Q8001"] = work({"en": "A letter"}, kind=HUMAN, P170=by_him)

    found = ask(WIKIDATA, "Alfred Sisley")

    assert {one.title for one in found.results} == {"Snow 0", "A print"}


def test_a_list_is_used_again_after_a_restart(ask: Ask, wikidata: Wikidata) -> None:
    with_sisley(wikidata, 60)
    first = ask(WIKIDATA, "Alfred Sisley")
    asked = len(wikidata.requests)

    assert ask(WIKIDATA, "Alfred Sisley") == first
    assert len(wikidata.requests) == asked


def test_an_answer_that_makes_no_sense_is_a_problem_of_the_source(
    ask: Ask, wikidata: Wikidata
) -> None:
    with_sisley(wikidata)
    wikidata.items["Q9000"]["id"] = 3

    with pytest.raises(SourceError, match="Wikidata did not answer as expected"):
        ask(WIKIDATA, "Alfred Sisley")


def test_a_kept_list_that_is_damaged_is_asked_for_again(
    ask: Ask, wikidata: Wikidata, tmp_path: Path
) -> None:
    with_sisley(wikidata)
    first = ask(WIKIDATA, "Alfred Sisley")
    for kept in tmp_path.glob("source-answers/*.json"):
        if kept.read_bytes().startswith(b"["):
            kept.write_text('[{"id": "Q9000"}, 3]')

    assert ask(WIKIDATA, "Alfred Sisley") == first


def test_the_long_answers_about_works_are_not_kept(
    ask: Ask, wikidata: Wikidata, tmp_path: Path
) -> None:
    """Wikidata sends 20KB about every work, and the kept answers share 200MB."""
    with_sisley(wikidata, 50)
    for number in range(50):
        wikidata.items[f"Q{9_000 + number}"]["claims"]["P9999"] = [
            text_value("x" * 20_000)
        ]

    ask(WIKIDATA, "Alfred Sisley")

    kept = sum(one.stat().st_size for one in tmp_path.glob("source-answers/*"))
    assert kept < 50_000
