"""What Artwall finds out about a work before the Curator is asked, so that a model only
has to judge: here for a work of a known artist, whose file has a wrong title."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import chosen
from artwall.core.codes import told
from artwall.curator.curating.advice import ADVICE
from artwall.curator.model.store import ModelStore
from artwall.curator.model.trial import Line, TrialResult
from support.by_artist import (
    ARTIST,
    RIGHT,
    RIGHT_TITLE,
    SEARCHED_TITLE,
    WRONG_TITLE,
    listing,
)
from support.curating import CHOSEN, curated, details, edit, saving
from support.curator_runs import artwork_id
from support.evidence import curate, evidence_of, shown_with
from support.fake_wikidata import Wikidata
from support.giving_up import without_pictures
from support.scripted_model import Calls, Script, Turn
from support.title_search import find_by_name, searches

BOTH = f"{ARTIST} {SEARCHED_TITLE}"
PICTURE = "The picture of the user's work"


def saving_recognized(**more: Any) -> Turn:
    """A turn that saves the result in which Artwall recognized the work."""

    def calls(script: Script) -> Calls:
        [found, *_] = evidence_of(script)["recognized"]
        given = {"verdict": "the same work", "notes": "The same."}
        return [
            ("save_details", {**given, "result": found["reference"], **CHOSEN, **more})
        ]

    return calls


def test_a_recognized_work_is_saved_with_the_first_answer(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    """The title is another one, so the Curator has to have seen both pictures."""
    script = curate(client, scripts, winter, saving_recognized())

    evidence = evidence_of(script)
    assert evidence["work"]["file"] == f"{WRONG_TITLE}.jpg"
    [found] = evidence["recognized"]
    assert (found["title"], found["artist"]) == (RIGHT_TITLE, ARTIST)
    assert (found["source"], found["same_picture"]) == ("Wikidata", True)
    assert evidence["other_results_left_out"] > 0
    assert not {"results", "searched", "works_by_artist"} & evidence.keys()
    assert shown_with(script) == [
        PICTURE,
        f"The picture of the recognized result {found['reference']}",
    ]
    assert evidence["pictures_after_this"] == shown_with(script)
    assert evidence["next"].startswith(ADVICE["recognized and shown"])
    assert "saved" in script.answers[0]
    after = details(client, winter)
    assert (after["title"], after["match_not_confirmed"]) == (RIGHT_TITLE, False)


def test_every_step_is_told_in_the_order_in_which_it_was_taken(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    curate(client, scripts, winter, saving_recognized())

    title = WRONG_TITLE.replace(" - ", " ")
    steps = details(client, winter)["curator_steps"]
    [compared] = [one for one in steps if one["code"].startswith("pictures-")]
    assert compared["code"] == "pictures-compared-and-recognized"
    assert steps == [
        told("details-read", title=title),
        told("picture-looked-at", title=title),
        told("source-searched", source="Wikidata", words=BOTH),
        told("source-searched", source="Wikidata", words=SEARCHED_TITLE),
        told("artist-looked-through", works=20, artist=ARTIST, source="Wikidata"),
        compared,
        told("result-looked-at", title=RIGHT_TITLE, source="Wikidata"),
        told("details-saved", title=title),
    ]


def test_it_works_in_programs_too(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    passed = ("answers", "tools", "pictures", "steps")
    lines = tuple(Line(one, passed=True) for one in passed)
    model.change(lambda one: one.with_test(one.connection, TrialResult(lines)))

    def save(script: Script) -> Any:
        [found] = evidence_of(script)["recognized"]
        return (
            f"await save_details(verdict='the same work',"
            f" result='{found['reference']}', notes='The same.', style='Impressionism')"
        )

    script = Script([save])
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    assert script.offered[0] == ["run_code"]
    assert len(script.pictures) == 2
    assert details(client, winter)["title"] == RIGHT_TITLE


def test_a_model_that_sees_no_pictures_gets_none(
    client: TestClient, scripts: list[Script], winter: str, model: ModelStore
) -> None:
    without_pictures(model)

    script = curate(client, scripts, winter, saving_recognized())

    assert script.pictures == []
    assert evidence_of(script)["next"].startswith(ADVICE["recognized, not shown"])
    assert "looked-at" not in str(details(client, winter)["curator_steps"])
    assert details(client, winter)["title"] == RIGHT_TITLE


def test_it_stops_searching_once_the_work_is_recognized(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    find_by_name(wikidata)
    edit(client, winter, {"title": RIGHT_TITLE, "artist": ARTIST})

    script = curate(client, scripts, winter)

    assert searches(wikidata) == [f"{ARTIST} {RIGHT_TITLE}"]
    assert "looked-through" not in str(details(client, winter)["curator_steps"])
    assert [one["title"] for one in evidence_of(script)["recognized"]] == [RIGHT_TITLE]


def test_the_curator_does_not_hear_of_sources_that_are_off(
    client: TestClient, scripts: list[Script], winter: str, wikidata: Wikidata
) -> None:
    del wikidata.items[f"Q{9_000 + RIGHT}"]

    script = curate(client, scripts, winter)

    told = str(script.first_request()).lower() + str(script.instructions[0]).lower()
    assert "wikiart" not in told
    assert "wikipedia" not in told


def test_with_every_source_off_it_hears_that_and_nothing_is_searched(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})

    script = curate(client, scripts, winter)

    evidence = evidence_of(script)
    assert evidence["problems"] == ["No source is switched on."]
    assert evidence.keys() == {
        "work",
        "may_change",
        "problems",
        "pictures_after_this",
    }


@pytest.mark.parametrize("sees", [True, False], ids=["sees pictures", "sees none"])
def test_for_the_lists_alone_only_the_work_and_its_picture_are_read(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    model: ModelStore,
    sees: bool,
) -> None:
    if not sees:
        without_pictures(model)
    script = Script([saving()])
    scripts.append(script)

    curated(client, winter, chosen(["style", "tags"], again=True))

    pictures = {"pictures_after_this"} if sees else set()
    assert evidence_of(script).keys() == {"work", "may_change"} | pictures
    assert evidence_of(script)["may_change"] == ["style", "tags"]
    assert shown_with(script) == ([PICTURE] if sees else [])
    assert wikidata.requests == []


def test_the_curator_can_still_compare_with_another_work(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    plain = artwork_id(client, "Plain.jpg")

    script = curate(client, scripts, plain, listing(like=winter), saving())

    assert script.answers[0]["works"][0]["title"] == RIGHT_TITLE
