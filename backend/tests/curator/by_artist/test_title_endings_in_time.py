"""The search for a title without its ending, when sources are slow or silent, and when
two searches run at the same time."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from artwall.curator.tools import title_search
from support.asking_again import DOWN, STILL_SILENT
from support.by_artist import searching_like
from support.curating import curated, details, saving
from support.fake_source import NOTHING, Answer, ByWords, InTurns, Museum
from support.scripted_model import Script, Turn
from support.title_endings import EMPTY, FULL, IBIS, WORK, asked, slowly
from support.title_search import answers_to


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


@pytest.mark.parametrize("first", [FULL, "Audubon ibis"])
def test_of_two_searches_in_one_turn_the_second_waits_for_the_whole_title(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    museum_only: Museum,
    first: str,
) -> None:
    """The whole title, which the Curator or Artwall searches, finds the work, so the
    title without its ending is not needed."""
    whole = slowly(0.6, {"data": [{**WORK, "title": FULL}]})
    # The other search is done long before that.
    museum_only.answers["/search"] = ByWords({FULL: whole}, otherwise=EMPTY)
    both: Turn = [
        ("search_sources", {"words": words, "like": ibis})
        for words in (first, "red bird")
    ]
    scripts.append(Script([both, saving(ibis)]))

    curated(client, ibis)

    assert FULL in asked(museum_only)
    assert IBIS not in asked(museum_only)


@pytest.mark.parametrize(
    ("second", "notes"),
    [
        (slowly(0.6, NOTHING), "Nothing clear."),
        (DOWN, f"Nothing clear. {STILL_SILENT}"),
    ],
    ids=["out of time", "down"],
)
def test_only_a_source_that_really_was_silent_is_named(
    client: TestClient,
    scripts: list[Script],
    ibis: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
    second: Answer,
    notes: str,
) -> None:
    """The whole title took most of the time that both have, so the source had no time
    to answer the shorter one."""
    monkeypatch.setattr(title_search, "SECONDS_FOR_ALL", 0.8)
    museum_only.answers["/search"] = InTurns([slowly(0.5, NOTHING), second])
    script = Script([saving(ibis), saving(ibis)])
    scripts.append(script)

    curated(client, ibis)

    assert asked(museum_only) == [FULL, IBIS]
    assert details(client, ibis)["curators_notes"] == notes
