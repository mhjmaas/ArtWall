"""Which sources count as silent, so that Artwall asks them once more, and what the
notes say when they stay so."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from artwall.curator.curating.task import curating_task
from artwall.curator.curating.tool import Saved
from artwall.curator.tools import asking_again
from artwall.lookup import client as source_client
from artwall.lookup.wikiart.sessions import Sessions
from support.asking_again import DOWN, STILL_SILENT, then
from support.by_artist import listing, searching_like
from support.curating import curated, details, edit, saving
from support.curator_runs import artwork_id
from support.fake_source import Answer, Museum
from support.fake_wikiart import LOGIN, WikiArt
from support.lookup_requests import NOWHERE, add_museum
from support.scripted_model import Script, Turn
from support.wikiart_requests import give_keys


def test_a_source_that_never_answers_is_named_in_the_notes_and_asked_once_more(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    script = Script(
        [
            searching_like(winter),
            saving(winter),
            searching_like(winter),
            saving(winter, notes="Still nothing."),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    assert not any("answered_since" in one for one in script.answers)
    after = details(client, winter)
    assert after["curators_notes"] == f"Still nothing. {STILL_SILENT}"
    # Twice by the Curator, and once by Artwall.
    assert museum_only.paths.count("/search") == 3


def slow(send: Callable[[bytes], object]) -> None:
    time.sleep(1)


@pytest.mark.parametrize(
    ("answer", "is_temporary"),
    [
        (Answer(stream=slow), True),
        (Answer({}, 502), True),
        (Answer({}, 404), False),
        (Answer({}, 403), False),
        (Answer(b"<html>"), False),
        (Answer({"other": []}), False),
    ],
    ids=["slow", "server error", "not there", "refused", "no JSON", "other fields"],
)
def test_only_a_source_that_does_not_answer_for_now_is_asked_again(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
    answer: Answer,
    is_temporary: bool,
) -> None:
    monkeypatch.setattr(source_client, "REQUEST_SECONDS", 0.3)
    museum_only.answers["/search"] = answer
    scripts.append(Script([searching_like(winter), saving(winter)]))

    curated(client, winter)

    assert museum_only.paths.count("/search") == (2 if is_temporary else 1)
    notes = details(client, winter)["curators_notes"]
    assert notes == f"Nothing clear.{f' {STILL_SILENT}' if is_temporary else ''}"


def test_a_source_that_cannot_be_reached_is_named(
    client: TestClient, scripts: list[Script], winter: str, museum: Museum
) -> None:
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    add_museum(client, museum, search_address=f"{NOWHERE}/search?q={{query}}")
    scripts.append(Script([searching_like(winter), saving(winter)]))

    curated(client, winter)

    assert details(client, winter)["curators_notes"].endswith(STILL_SILENT)


def test_a_source_that_cannot_list_works_is_not_asked_again(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    scripts.append(Script([listing(like=winter), saving(winter)]))

    curated(client, winter)

    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_the_sentence_is_never_cut_off(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    reason = "Nothing in the lists is close."
    last = {"style": None, "why_no_style": reason, "notes": "Looked at it. " * 42}
    scripts.append(Script([searching_like(winter), saving(winter, **last)]))

    curated(client, winter)

    notes = details(client, winter)["curators_notes"]
    assert len(notes) <= 600
    assert notes.endswith(f" it. {STILL_SILENT} No style: {reason}")


@pytest.mark.parametrize("ends", ["SECONDS_TO_DECIDE", "REQUESTS_TO_DECIDE"])
def test_near_the_end_of_the_task_the_source_is_only_named(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
    ends: str,
) -> None:
    """A task that reaches a limit saves nothing at all."""
    monkeypatch.setattr(asking_again, ends, 10_000)
    museum_only.answers["/search"] = DOWN
    scripts.append(Script([searching_like(winter), saving(winter)]))

    curated(client, winter)

    assert museum_only.paths.count("/search") == 1
    assert details(client, winter)["curators_notes"].endswith(STILL_SILENT)


def test_a_source_that_was_switched_off_meanwhile_is_left_alone(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    [museum] = [
        one["id"]
        for one in client.get("/api/sources").json()["sources"]
        if one["name"] == "Museum"
    ]
    sources = client.app.state.curator.library.sources  # type: ignore[attr-defined]

    scripts.append(
        Script(
            [
                searching_like(winter),
                then(lambda: sources.set_enabled(museum, False), saving(winter)),
            ]
        )
    )

    curated(client, winter)

    assert museum_only.paths.count("/search") == 1
    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_the_sentence_is_for_the_works_that_the_source_was_asked_about(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    """A task can hold a few works by one artist, which the trial tries out."""
    museum_only.answers["/search"] = DOWN
    other = artwork_id(client, "Plain.jpg")
    # Otherwise Artwall asks the museum for its title.
    edit(client, other, {"title": "Untitled"})
    curator = client.app.state.curator  # type: ignore[attr-defined]
    lists = curator.library.catalog.lists.lists()

    def notes_after(search: Turn) -> list[str]:
        scripts.append(Script([search, saving(winter), saving(other)]))
        saved: Saved = {}
        task = curating_task((winter, other), saved, lists=lists)
        client.portal.call(curator.run, task)  # type: ignore[attr-defined]
        return [saved[one].notes for one in (winter, other)]

    with_silence = f"Nothing clear. {STILL_SILENT}"
    assert notes_after(searching_like(winter)) == [with_silence, "Nothing clear."]
    # Nothing tells which of them it was about.
    about_both: Turn = [("search_sources", {"words": "Sisley"})]
    assert notes_after(about_both) == [with_silence, with_silence]
    assert museum_only.paths.count("/search") == 4


def refuse_keys(wikiart: WikiArt) -> None:
    wikiart.refuses_all = True


def refuse_to_answer(wikiart: WikiArt) -> None:
    wikiart.blocks_all = True


def fail_to_sign_in(wikiart: WikiArt) -> None:
    wikiart.broken = {LOGIN}


@pytest.mark.parametrize(
    ("change", "is_temporary"),
    [(refuse_keys, False), (refuse_to_answer, False), (fail_to_sign_in, True)],
)
def test_a_refused_sign_in_is_no_reason_to_ask_again(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikiart: WikiArt,
    change: Callable[[WikiArt], None],
    is_temporary: bool,
) -> None:
    give_keys(client)
    client.app.state.curator.library.courtesy.sessions = Sessions()  # type: ignore[attr-defined]
    change(wikiart)
    before = len(wikiart.asked_for(LOGIN))
    scripts.append(
        Script(
            [
                [("search_sources", {"words": "Sisley"})],
                [("search_wikiart", {"words": "Sisley", "like": winter})],
                saving(winter),
            ]
        )
    )

    curated(client, winter)

    assert len(wikiart.asked_for(LOGIN)) - before == (2 if is_temporary else 1)
    notes = details(client, winter)["curators_notes"]
    assert ("WikiArt did not answer" in notes) is is_temporary
