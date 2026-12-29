"""What still lacks the chosen language once a work is curated is translated right after
that, such as a description that came with the file."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.catalog.saving.choices import Choices
from artwall.catalog.store import Catalog
from support.after_curating import curate, curating, is_curated
from support.curating import (
    choosing_each,
    details,
    edit,
    ended,
    saving,
    searching,
    start,
    statuses,
)
from support.curating_in_dutch import (
    DUTCH,
    DUTCH_NOTES,
    ENGLISH,
    ENGLISH_NOTES,
    SIGNAC,
    matching,
)
from support.curator_runs import artwork_id
from support.language_requests import speak
from support.queue_requests import queue_status, queue_until
from support.scripted_model import Script
from support.translating import match
from support.translating_works import BESCHRIJVING, DESCRIPTION, MUSEUM, told, words
from support.translating_works import saving as translating
from support.work_texts import described

DETAILS = frozenset({"details"})
WITHOUT_SIDECAR = pytest.mark.parametrize("own", [None], indirect=True)


def test_new_art_with_an_english_sidecar_gets_its_description_in_dutch(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    speak(client, "nl")
    first, rest = curating(), Script([translating(description=BESCHRIJVING)])
    scripts += [first, rest]

    assert curate(client, signac)["result"] == "curated"

    assert is_curated(client, signac)
    assert described(client, SIGNAC) == {"en": DESCRIPTION, "nl": BESCHRIJVING}
    origin = details(client, signac)["origins"]["description"]
    assert origin["type"] == "curator"
    # Nothing but that, in one short task without tools to search with.
    assert set(told(rest)) <= {"work", "names", "description"}
    assert rest.offered == [["save_translation"]]
    steps = [one["code"] for one in details(client, signac)["curator_steps"]]
    assert "texts-translated" not in steps
    queue_until(client, lambda now: now["busy"] == [])


def test_what_a_user_typed_is_translated_and_stays(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    edit(client, signac, {"description": ENGLISH})
    speak(client, "nl")
    scripts += [curating(), Script([translating(description=DUTCH)])]

    curate(client, signac)

    mine = described(client, SIGNAC)
    assert (mine["en"], mine["nl"]) == (ENGLISH, DUTCH)
    speak(client, "en")
    assert details(client, signac)["origins"]["description"] == {"type": "user"}


@pytest.mark.parametrize(
    ("language", "own"),
    [("en", DESCRIPTION), ("nl", BESCHRIJVING), ("nl", "Aan zee.")],
    indirect=["own"],
)
def test_who_uses_one_language_pays_for_no_request_more(
    client: TestClient,
    scripts: list[Script | Model],
    signac: str,
    language: str,
    own: str,
) -> None:
    """The artist of the match has no Dutch name, and of a short text nobody knows the
    language. Neither is worth a request."""
    speak(client, language)
    script = curating(notes=ENGLISH_NOTES if language == "en" else DUTCH_NOTES)
    never = Script([translating(description="…")])
    scripts += [script, never]

    curate(client, signac)

    # Searching, saving, and its last words.
    assert len(script.requests) == 3
    assert never.requests == []
    assert details(client, signac)["description"] == own


@pytest.fixture
def switched(client: TestClient) -> TestClient:
    """An Artwall that was switched to Dutch after its art was there."""
    match(client, "Seascapes/Die Welle.jpg", "The Wave", MUSEUM)
    speak(client, "nl")
    return client


SHORT = pytest.mark.parametrize("own", ["A boat."], indirect=True)


@SHORT
def test_after_a_switch_the_model_tells_the_language_of_a_short_text(
    switched: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    """Once it did, nobody asks for that text again."""
    answer = {"description": "Een boot.", "description_language": "English"}
    scripts += [curating(), Script([translating(**answer)])]

    curate(switched, signac)

    assert described(switched, SIGNAC) == {"en": "A boat.", "nl": "Een boot."}
    never = Script([translating(**answer)])
    scripts += [curating(), never]
    curate(switched, signac)
    assert never.requests == []


@pytest.mark.parametrize("own", ["Aan zee."], indirect=True)
def test_a_short_text_in_the_language_itself_is_asked_about_once(
    switched: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    same = {"description": "Aan zee.", "description_language": "Dutch"}
    scripts += [curating(), Script([translating(**same)])]

    curate(switched, signac)

    assert described(switched, SIGNAC) == {"nl": "Aan zee."}
    never = Script([translating(**same)])
    scripts += [curating(), never]
    curate(switched, signac)
    assert never.requests == []


@SHORT
def test_a_model_that_does_not_tell_the_language_is_not_asked_for_ever(
    switched: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    rest = Script([translating(description="Een boot.")] * 2)
    scripts += [curating(), rest]

    curate(switched, signac)

    assert described(switched, SIGNAC)["nl"] == "Een boot."
    never = Script([translating(description="Een boot.")])
    scripts += [curating(), never]
    curate(switched, signac)
    assert never.requests == []


@WITHOUT_SIDECAR
def test_what_the_curator_just_wrote_in_another_language_is_left_to_an_order(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    """It was asked for that twice already."""
    speak(client, "nl")
    never = Script([translating(description=DUTCH)])
    search = searching("Signac La Rochelle")
    twice = [matching(ENGLISH), matching(ENGLISH)]
    scripts += [Script([search, *twice]), never]

    curate(client, signac)

    assert described(client, SIGNAC) == {"en": ENGLISH}
    assert never.requests == []


@WITHOUT_SIDECAR
def test_filling_in_what_is_missing_translates_a_description_in_another_language(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    scripts.append(curating(description=ENGLISH, notes=ENGLISH_NOTES))
    curate(client, signac)
    speak(client, "nl")
    first, rest = curating(), Script([translating(description=DUTCH)])
    scripts += [first, rest]

    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.queue.add([signac], "chosen", Choices(DETAILS))
    queue_until(client, lambda now: rest.requests != [] and now["busy"] == [])

    assert described(client, SIGNAC) == {"en": ENGLISH, "nl": DUTCH}
    assert told(rest)["description"]["text"] == ENGLISH


def test_who_asks_for_something_else_gets_no_description(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    speak(client, "nl")
    never = Script([translating(description=BESCHRIJVING)])
    scripts += [choosing_each(notes=DUTCH_NOTES), never]

    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.queue.add([signac], "chosen", Choices(frozenset({"style"})))
    queue_until(client, lambda now: now["counts"]["waiting"] == 0 and not now["busy"])

    assert never.requests == []


def test_the_wall_has_the_match_while_the_rest_is_translated(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    speak(client, "nl")
    rest = Script([translating(description=BESCHRIJVING)], hold_before=0)
    scripts += [curating(), rest]
    start(client, signac)
    assert rest.held.wait(10)

    now = queue_status(client)

    assert (now["leads"], now["counts"]["waiting"]) == ("curating", 0)
    assert [one["id"] for one in now["busy"]] == [signac]
    assert is_curated(client, signac)
    assert statuses(client)[signac]["running"]
    rest.gate.set()
    ended(client, signac)


def test_what_is_hidden_meanwhile_goes_to_nobody_and_nothing_is_saved(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    speak(client, "nl")
    rest = Script([translating(description="null")] * 3, hold_before=0)
    scripts += [curating(), rest]
    start(client, signac)
    assert rest.held.wait(10)

    edit(client, signac, {"kind": "ai-image"})
    rest.gate.set()
    ended(client, signac)

    assert len(rest.requests) == 1
    assert described(client, SIGNAC) == {"und": DESCRIPTION}


def test_a_language_that_a_user_cleared_stays_empty(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    speak(client, "nl")
    edit(client, signac, {"description": DUTCH})
    edit(client, signac, {"description": None})
    speak(client, "en")
    edit(client, signac, {"description": DESCRIPTION})
    speak(client, "nl")
    never = Script([translating(description=BESCHRIJVING)])
    scripts += [curating(), never]

    curate(client, signac)

    assert never.requests == []
    assert words(client, path=SIGNAC)["description"] == ""


def test_no_more_works_run_at_once_and_the_others_do_not_wait_for_it(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    """A work of which only the rest is translated waits for nothing any more."""
    change = {"address": "http://model.example/v1", "model": "fake", "at_once": 2}
    client.put("/api/curator/model", json=change).raise_for_status()
    speak(client, "nl")
    rest = Script([translating(description=BESCHRIJVING)], hold_before=0)
    scripts += [curating(), rest]
    start(client, signac)
    assert rest.held.wait(10)
    scripts.append(Script([saving(notes=DUTCH_NOTES)]))

    wave = artwork_id(client, "Die Welle.jpg")
    assert curate(client, wave)["result"] == "unable-to-match"

    rest.gate.set()
    ended(client, signac)
