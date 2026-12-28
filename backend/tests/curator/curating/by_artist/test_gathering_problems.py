"""What does not work while Artwall gathers is told, and never ends the task: silent and
busy sources, pictures that cannot be had, and a work that is gone."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from artwall.curator.curating import gathering
from artwall.curator.curating.advice import ADVICE
from support.asking_again import DOWN, SILENT_AGAIN, SNOW, STILL_SILENT, told_again
from support.by_artist import (
    ARTIST,
    IBIS,
    LONG_TITLE,
    RIGHT,
    RIGHT_TITLE,
    SEARCHED_TITLE,
    listing,
)
from support.curating import curated, details, saving
from support.evidence import curate, evidence_of, shown_with
from support.fake_source import NOTHING, Answer, InTurns, Museum
from support.fake_wikidata import Wikidata
from support.lookup_requests import add_museum
from support.scripted_model import Script
from support.title_search import searches_in
from support.wikiart_requests import give_keys

BOTH = f"{ARTIST} {SEARCHED_TITLE}"


def test_a_silent_source_is_left_alone_and_asked_for_all_of_it_before_giving_up(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = InTurns(
        [DOWN, Answer(NOTHING), Answer({"data": [SNOW]})]
    )

    script = curate(client, scripts, winter)

    [searched] = evidence_of(script)["searched"]
    assert searched["words"] == BOTH
    assert "problem" in searched["sources"][0]
    assert searches_in(museum_only) == [BOTH, BOTH, SEARCHED_TITLE]
    [found] = told_again(script)["found"]
    assert found["searched_for"] == SEARCHED_TITLE
    assert "Artwall recognized" in script.answers[0]["problem"]


def test_an_artists_works_are_asked_for_again_too(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    wikidata.broken = True

    def recovered(script: Script) -> list[tuple[str, dict[str, object]]]:
        wikidata.broken = False
        turn = saving()
        assert callable(turn)
        return turn(script)

    script = Script([recovered, saving()])
    scripts.append(script)
    curated(client, winter)

    [found] = told_again(script)["found"]
    assert found["works_by"] == ARTIST
    assert found["works"][0]["title"] == RIGHT_TITLE


def test_a_source_that_stays_silent_is_asked_once_more_and_named(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    """Not for each of the searches, because each can take minutes."""
    museum_only.answers["/search"] = DOWN

    script = curate(client, scripts, winter)

    assert searches_in(museum_only) == [BOTH, BOTH]
    assert script.answers[0]["changed"] == [SILENT_AGAIN]
    assert list(script.answers[1]) == ["saved"]
    assert details(client, winter)["curators_notes"] == f"Nothing clear. {STILL_SILENT}"


def test_a_source_that_is_silent_for_a_later_search_is_asked_for_that_again(
    client: TestClient, scripts: list[Script], ibis: str, museum_only: Museum
) -> None:
    empty = Answer(NOTHING)
    museum_only.answers["/search"] = InTurns([empty, DOWN, empty])

    curate(client, scripts, ibis)

    first = f"John James Audubon {LONG_TITLE}"
    assert searches_in(museum_only) == [first, LONG_TITLE, LONG_TITLE, IBIS]
    assert details(client, ibis)["curators_notes"] == "Nothing clear."


def test_a_source_that_refuses_is_asked_once_and_the_others_go_on(
    client: TestClient, scripts: list[Script], winter: str, museum: Museum
) -> None:
    museum.answers["/search"] = Answer({}, 404)
    add_museum(client, museum)

    script = curate(client, scripts, winter)

    assert searches_in(museum) == [BOTH]
    # Wikidata has it in its list.
    assert evidence_of(script)["recognized"][0]["title"] == RIGHT_TITLE


def test_a_picture_of_the_work_that_cannot_be_read_is_told(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The sources are searched all the same, but not for all the works of the artist,
    which only their pictures tell apart."""

    def unreadable(*_: object) -> bytes:
        raise OSError("truncated")

    monkeypatch.setattr("artwall.curator.tools.art._thumbnail", unreadable)
    wikidata.items[f"Q{9_000 + RIGHT}"]["labels"]["en"]["value"] = SEARCHED_TITLE

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    problem = "Could not look at a picture: The picture could not be read."
    assert evidence["problems"] == [problem]
    assert [one["title"] for one in evidence["results"]] == [SEARCHED_TITLE]
    assert "works_by_artist" not in evidence
    assert shown_with(script) == []
    step = told("own-picture-not-looked-at", why=told("picture-not-readable"))
    assert step in details(client, winter)["curator_steps"]


def test_a_picture_of_the_result_that_cannot_be_had_is_told(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(gathering, "SECONDS_FOR_PICTURE", 0.0)

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    assert evidence["recognized"][0]["title"] == RIGHT_TITLE
    assert evidence["problems"] == [
        "Could not look at a found picture: It took too long."
    ]
    assert shown_with(script) == ["The picture of the user's work"]
    # The Curator still has to look at the other.
    assert evidence["next"].startswith(ADVICE["recognized, not shown"])
    assert "look at its picture" in evidence["next"]


@pytest.mark.parametrize("is_there", [True, False], ids=["no art", "gone"])
def test_a_work_that_is_gone_or_no_art_any_more_asks_no_model(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    is_there: bool,
) -> None:
    script = Script([saving()])
    scripts.append(script)
    if is_there:
        client.put("/api/folders/mark", json={"folder": "Seascapes", "kind": "other"})
    work = winter if is_there else f"sha256:{'0' * 64}"

    ended = curated(client, work)

    assert ended["result"] == "gone"
    assert ended["message"] == (
        told("no-art-any-more") if is_there else told("work-gone")
    )
    assert script.requests == []


def test_when_every_source_is_silent_wikiart_lists_the_artist_at_once(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    """Artwall asks the silent ones for that itself before the work is given up."""
    give_keys(client)
    wikidata.broken = True

    script = curate(client, scripts, winter, listing(where="wikiart"), saving())

    assert "Use list_artist_works" not in str(script.answers[0])
    assert script.answers[0]["sources"][0]["source"] == "WikiArt"
