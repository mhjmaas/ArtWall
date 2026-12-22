"""A title whose ending a source does not have, such as "from Birds of America": when the
title recognizes nothing, Artwall searches once more without the ending."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.tools import title_search
from support.asking_again import DOWN, SNOW, STILL_SILENT
from support.by_artist import RIGHT, looking_at_new, searching_like
from support.client import rescan
from support.curating import curated, details, edit, saving, searching
from support.curator_runs import artwork_id
from support.fake_source import NOTHING, Answer, InTurns, Museum
from support.fake_wikiart import SEARCH, WikiArt
from support.fake_wikidata import Wikidata
from support.giving_up import refused_for_the_picture
from support.paintings import brushwork
from support.scripted_model import Script
from support.title_search import answers_to, hang, searches
from support.wikiart_requests import give_keys

IBIS = "Scarlet Ibis"
ENDING = "from Birds of America"
FULL = f"{IBIS} {ENDING}"
EMPTY = Answer(NOTHING)
WORK = {**SNOW, "title": IBIS, "artist_title": "Robert Havell"}


@pytest.fixture
def ibis(client: TestClient, art_root: Path) -> str:
    """The ID of a print whose file has more in its title than the sources."""
    file = art_root / "Seascapes" / f"John James Audubon - {FULL}.jpg"
    brushwork(RIGHT).resize((800, 600)).save(file)
    rescan(client)
    return artwork_id(client, file.name)


def asked(museum: Museum) -> list[str]:
    """Return the words of the searches in the museum."""
    return [one["query"]["q"][0] for one in museum.requests if one["path"] == "/search"]


def test_a_work_is_found_without_the_ending_of_its_title(
    client: TestClient, scripts: list[Script], ibis: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, IBIS, RIGHT)
    script = Script(
        [
            searching_like(ibis, "Audubon red bird"),
            looking_at_new(ibis),
            looking_at_new(ibis, save=True),
        ]
    )
    scripts.append(script)

    assert curated(client, ibis)["result"] == "curated"

    found = script.answers[0]["title_search"]
    assert found["words"] == IBIS
    assert "without its ending" in found["why"]
    [result] = found["sources"][0]["results"]
    assert result["same_picture"] is True
    assert searches(wikidata) == ["Audubon red bird", FULL, IBIS]
    after = details(client, ibis)
    assert (after["title"], after["artist"]) == (IBIS, "Robert Havell")


@pytest.mark.parametrize("before_giving_up", [False, True])
def test_when_it_is_not_recognized_only_the_steps_tell_of_it(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
    before_giving_up: bool,
) -> None:
    """The answer is the same as without that search."""
    hang(wikidata, 1, IBIS, 30)
    search = (
        searching("Audubon red bird")
        if before_giving_up
        else searching_like(ibis, "Audubon red bird")
    )

    def answers() -> list[Any]:
        script = Script([search, saving(ibis)])
        scripts.append(script)
        curated(client, ibis)
        return script.answers

    with_it = answers()
    assert searches(wikidata).count(IBIS) == 1
    assert f"Searched Wikidata for “{IBIS}”" in details(client, ibis)["curator_steps"]

    monkeypatch.setattr(title_search, "shorter_to_search", lambda *_: None)
    assert answers() == with_it
    assert IBIS not in str(with_it).replace(FULL, "")


@pytest.mark.parametrize(
    ("title", "shorter"),
    [
        (FULL, IBIS),
        (f"{IBIS} (Plate 397)", IBIS),
        (f"{IBIS} [detail]", IBIS),
        (f"{IBIS}, 1837", IBIS),
        (f"{IBIS} - Havell edition", IBIS),
        (f"{IBIS} — Havell edition", IBIS),
        (f"{IBIS}, Plate 397, {ENDING}", IBIS),
        # What is left of the first tells too little, so only the last goes.
        ("View, Tahiti from the Sea", "View, Tahiti"),
        ("From the Lake, No. 1", "From the Lake"),
        ("View from the Window", None),
        ("Composition, 1921", None),
        ("Still Life (Apples)", None),
        ("397, Scarlet Ibis", None),
        ("No. 5 (Red)", None),
        ("Untitled from a Series", None),
        ("Self-Portrait", None),
        ("Blue-Green Harbour", None),
        ("Vue de la mer", None),
        (IBIS, None),
    ],
)
def test_which_endings_can_be_left_out(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    wikidata: Wikidata,
    title: str,
    shorter: str | None,
) -> None:
    edit(client, ibis, {"title": title, "artist": "John James Audubon"})

    answers_to(client, scripts, ibis, "red bird")

    without_the_first = searches(wikidata)[1:]
    assert without_the_first == [title, *([shorter] if shorter else [])]


def test_it_is_searched_once_for_a_work(
    client: TestClient, scripts: list[Script], ibis: str, wikidata: Wikidata
) -> None:
    answers_to(client, scripts, ibis, "red bird", "Audubon bird")

    assert searches(wikidata) == ["red bird", FULL, IBIS, "Audubon bird"]


def test_after_a_search_of_the_curator_for_the_whole_title_it_is_searched_as_well(
    client: TestClient, scripts: list[Script], ibis: str, wikidata: Wikidata
) -> None:
    answers_to(client, scripts, ibis, FULL)

    assert searches(wikidata) == [FULL, IBIS]


def test_words_that_were_compared_already_are_not_searched_again(
    client: TestClient, scripts: list[Script], ibis: str, wikidata: Wikidata
) -> None:
    answers_to(client, scripts, ibis, IBIS, "red bird")

    assert searches(wikidata) == [IBIS, FULL, "red bird"]


def test_a_work_that_the_whole_title_finds_needs_no_other_search(
    client: TestClient, scripts: list[Script], ibis: str, wikidata: Wikidata
) -> None:
    hang(wikidata, 1, FULL, RIGHT)

    answers_to(client, scripts, ibis, "red bird")

    assert searches(wikidata) == ["red bird", FULL]


def test_before_giving_up_it_is_searched_too_and_a_recognized_work_is_told(
    client: TestClient, scripts: list[Script], ibis: str, museum_only: Museum
) -> None:
    by_audubon = {**WORK, "artist_title": "John James Audubon"}
    museum_only.answers["/search"] = InTurns([EMPTY, Answer({"data": [by_audubon]})])
    script = Script([saving(ibis), saving(ibis)])
    scripts.append(script)

    curated(client, ibis)

    assert asked(museum_only) == [FULL, IBIS]
    first = script.answers[0]
    assert refused_for_the_picture(first)
    assert first["title_search"]["words"] == IBIS


def test_wikiart_and_wikipedia_are_not_asked_for_it(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    wikidata: Wikidata,
    wikiart: WikiArt,
) -> None:
    give_keys(client)
    client.put("/api/sources/wikipedia/enabled", json={"enabled": True})

    answers_to(client, scripts, ibis, "red bird")

    assert IBIS in searches(wikidata)
    assert wikiart.asked_for(SEARCH) == []
    assert not [one for one in wikidata.requests if "wikipedia" in one["path"]]


def test_both_searches_together_keep_to_the_time_of_one(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def slow(send: Callable[[bytes], object]) -> None:
        time.sleep(0.5)
        send(b'{"data": []}')

    monkeypatch.setattr(title_search, "SECONDS_FOR_ALL", 0.8)
    museum_only.answers["/search"] = InTurns([EMPTY, *[Answer(stream=slow)] * 2, EMPTY])

    answers_to(client, scripts, ibis, "red bird")

    # There was no time for the second any more, so it is asked again later.
    assert asked(museum_only) == ["red bird", FULL, IBIS, IBIS]
    steps = details(client, ibis)["curator_steps"]
    assert "Could not search Museum: Museum took too long to answer." in steps


def test_a_source_that_was_silent_for_the_title_is_asked_for_both_later(
    client: TestClient, scripts: list[Script], ibis: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns(
        [EMPTY, DOWN, EMPTY, Answer({"data": [WORK]})]
    )
    script = Script([searching_like(ibis, "red bird"), saving(ibis)])
    scripts.append(script)

    curated(client, ibis)

    assert asked(museum_only) == ["red bird", FULL, FULL, IBIS]
    [found] = script.answers[1]["answered_since"]["found"]
    assert found["searched_for"] == IBIS
    assert details(client, ibis)["curators_notes"] == "Nothing clear."


@pytest.mark.parametrize(
    ("later", "notes"),
    [(EMPTY, "Nothing clear."), (DOWN, f"Nothing clear. {STILL_SILENT}")],
    ids=["answers later", "stays silent"],
)
def test_a_source_that_was_silent_for_this_search_only_is_asked_once_more(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    museum_only: Museum,
    later: Answer,
    notes: str,
) -> None:
    """The Curator does not hear of it, and the user only when the source was silent
    twice, because then curating again can still find the work."""
    museum_only.answers["/search"] = InTurns([EMPTY, EMPTY, DOWN, later])
    script = Script([searching_like(ibis, "red bird"), saving(ibis), saving(ibis)])
    scripts.append(script)

    curated(client, ibis)

    assert asked(museum_only) == ["red bird", FULL, IBIS, IBIS]
    assert "problem" not in str(script.answers[0])
    assert [list(one) for one in script.answers[1:]] == [["saved"], ["saved"]]
    assert details(client, ibis)["curators_notes"] == notes


def test_a_source_that_stays_silent_for_the_title_is_not_asked_for_this(
    client: TestClient, scripts: list[Script], ibis: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns([EMPTY, DOWN])
    scripts.append(
        Script([searching_like(ibis, "red bird"), saving(ibis), saving(ibis)])
    )

    curated(client, ibis)

    assert asked(museum_only) == ["red bird", FULL, FULL]
    assert details(client, ibis)["curators_notes"] == f"Nothing clear. {STILL_SILENT}"
