"""Nothing that is hidden from the Curator goes to the model with a translation."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.artworks.origins import CURATOR
from artwall.artworks.record import Candidate
from artwall.artworks.texts import Text
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import told as as_code
from support.client import rescan
from support.edit_requests import detail, save
from support.files import make_image
from support.pictures_to_add import mark
from support.queue_requests import ask as tell_queue
from support.scripted_model import Script
from support.translating import HARVEST, MILL, PHOTO, save_found, until
from support.translating_works import (
    ALL,
    BESCHRIJVING,
    ask,
    saving,
    state,
    told,
    translated,
    words,
)
from support.work_texts import give_texts

SECRET = "It is like the one in your folder Photos/Robots."


def everything(script: Script) -> str:
    return str(script.requests)


@pytest.fixture
def robots(harvest: TestClient, art_root: Path) -> TestClient:
    """A folder that is hidden from the Curator."""
    make_image(art_root / "Photos" / "Robots" / "One.png", (1, 2, 90))
    rescan(harvest)
    return harvest


def test_a_note_that_names_a_hidden_folder_stays_as_it_is(
    robots: TestClient, scripts: list[Script | Model]
) -> None:
    """It is neither a failure nor asked for again, and the rest is translated."""
    give_texts(robots, "notes", HARVEST, en=Text(SECRET, CURATOR))
    script = Script([saving(title="De oogst", description=BESCHRIJVING)])
    scripts.append(script)
    before = robots.get("/api/translations").json()["works_lacking"]

    translated(robots)

    assert "Robots" not in everything(script)
    assert words(robots) == {**ALL, "notes": None}
    assert detail(robots, HARVEST)["curators_notes"] == SECRET
    assert state(robots) == (False, False)
    assert robots.get("/api/translations").json()["works_lacking"] == before - 1
    assert not ask(robots)


def test_once_the_folder_is_art_the_note_can_be_translated(
    robots: TestClient, scripts: list[Script | Model]
) -> None:
    give_texts(robots, "notes", HARVEST, en=Text(SECRET, CURATOR))
    scripts.append(Script([saving(title="De oogst", description=BESCHRIJVING)]))
    translated(robots)

    mark(robots, "Photos/Robots", "art")

    assert state(robots) == (True, False)
    dutch = "Het lijkt op dat in je map Photos/Robots."
    scripts.append(Script([saving(notes=dutch)]))
    translated(robots)
    assert words(robots)["notes"] == dutch


def test_a_folder_that_is_hidden_while_the_model_translates(
    robots: TestClient, scripts: list[Script | Model]
) -> None:
    """The task starts again without the note, before the next request."""
    mark(robots, "Photos/Robots", "art")
    give_texts(robots, "notes", HARVEST, en=Text(SECRET, CURATOR))
    script = Script(
        [
            saving(title="De oogst"),
            saving(title="De oogst", description=BESCHRIJVING),
        ],
        hold_before=0,
    )
    scripts.append(script)
    ask(robots)
    assert script.held.wait(10)

    mark(robots, "Photos/Robots", "ai-image")
    script.gate.set()
    until(lambda: not state(robots)[1])

    assert "Robots" in str(script.requests[0])
    assert "Robots" not in str(script.requests[1])
    assert words(robots) == {**ALL, "notes": None}


@pytest.mark.parametrize("how", ["its kind", "its folder"])
def test_a_work_that_is_no_art_any_more_leaves_the_queue(
    harvest: TestClient, scripts: list[Script | Model], how: str
) -> None:
    tell_queue(harvest, "pause")
    ask(harvest)

    if how == "its kind":
        save(harvest, {"kind": "ai-image"}, HARVEST)
    else:
        mark(harvest, "Art", "other")

    assert state(harvest) == (False, False)
    tell_queue(harvest, "continue")
    # As art again it was never curated, so it does not wait either.
    if how == "its kind":
        save(harvest, {"kind": "art"}, HARVEST)
    else:
        mark(harvest, "Art", "art")
    assert not state(harvest)[1]


def test_a_work_that_is_marked_while_the_model_translates_it(
    harvest: TestClient, scripts: list[Script | Model]
) -> None:
    script = Script([saving(title="De oogst"), saving(**ALL)], hold_before=0)
    scripts.append(script)
    ask(harvest)
    assert script.held.wait(10)

    save(harvest, {"kind": "ai-image"}, HARVEST)
    script.gate.set()
    until(lambda: script.answers or len(script.requests) > 0)
    until(lambda: not harvest.get("/api/curator/queue").json()["busy"])

    assert len(script.requests) == 1
    assert words(harvest) == {"title": None, "description": None, "notes": None}


def test_the_reasons_come_along_but_for_those_that_name_something_hidden(
    robots: TestClient, scripts: list[Script | Model]
) -> None:
    def candidate(why: str) -> Candidate:
        return Candidate(
            "museum", "Museum", "Mill", None, None, None, None, (), None, None,
            {"en": why},
        )  # fmt: skip

    note = as_code("no-style-fits", why="It is a page.")
    found = Curation(
        "unable-to-match",
        "Found nothing.",
        candidates=(
            candidate("The mill has other sails"),
            candidate("It is in your folder Robots"),
        ),
        artwalls_notes=(note,),
    )
    save_found(robots, MILL, found)
    given = [
        {"number": 1, "text": "Het is een pagina."},
        {"number": 2, "text": "De molen heeft andere wieken"},
    ]
    script = Script([saving(notes="Niets gevonden.", reasons=given)])
    scripts.append(script)

    translated(robots, MILL)

    assert [one["text"] for one in told(script)["reasons"]] == [
        "It is a page.",
        "The mill has other sails",
    ]
    work = detail(robots, MILL)
    assert [one["why"] for one in work["curator_candidates"]] == [
        "De molen heeft andere wieken",
        "It is in your folder Robots",
    ]
    assert work["artwalls_notes"][0]["values"] == {"why": "Het is een pagina."}
    assert re.search("Robots", everything(script)) is None
    assert not state(robots, PHOTO)[0]
