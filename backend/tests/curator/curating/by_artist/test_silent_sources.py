"""Which sources count as silent, so that Artwall asks them once more, and what the
notes say when they stay so."""

from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import ToldCode, told
from artwall.curator import workbench
from artwall.curator.curating.saving.tool import Saved
from artwall.curator.curating.task import curating_task
from artwall.lookup.asking import client as source_client
from artwall.lookup.wikiart.sessions import Sessions
from support.asking_again import DOWN, STILL_SILENT, then
from support.by_artist import listing, searching_like
from support.curating import both_notes, curated, details, saving
from support.curator_runs import artwork_id
from support.fake_source import Answer, Museum
from support.fake_wikiart import LOGIN, WikiArt
from support.lookup_requests import NOWHERE, add_museum
from support.scripted_model import Script, Turn
from support.wikiart_requests import give_keys

pytestmark = pytest.mark.usefixtures("nothing_to_go_by")


def test_a_source_that_never_answers_is_named_in_the_notes_and_asked_once_more(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    script = Script(
        [
            searching_like(winter),
            saving(),
            searching_like(winter),
            saving(notes="Still nothing."),
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    assert not any("answered_since" in one for one in script.answers)
    after = details(client, winter)
    assert after["curators_notes"] == "Still nothing."
    assert after["artwalls_notes"] == [STILL_SILENT]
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
    scripts.append(Script([searching_like(winter), saving()]))

    curated(client, winter)

    assert museum_only.paths.count("/search") == (2 if is_temporary else 1)
    silent = [STILL_SILENT] if is_temporary else []
    assert both_notes(client, winter) == ("Nothing clear.", silent)


def test_a_source_that_cannot_be_reached_is_named(
    client: TestClient, scripts: list[Script], winter: str, museum: Museum
) -> None:
    client.put("/api/sources/wikidata/enabled", json={"enabled": False})
    add_museum(client, museum, search_address=f"{NOWHERE}/search?q={{query}}")
    scripts.append(Script([searching_like(winter), saving()]))

    curated(client, winter)

    assert details(client, winter)["artwalls_notes"] == [STILL_SILENT]


def test_a_source_that_cannot_list_works_is_not_asked_again(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    scripts.append(Script([listing(like=winter), saving()]))

    curated(client, winter)

    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_the_sentence_takes_no_room_of_the_notes(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    museum_only.answers["/search"] = DOWN
    reason = "Nothing in the lists is close."
    long = ("Looked at it. " * 42).strip()
    last = {"style": None, "why_no_style": reason, "notes": long}
    scripts.append(Script([searching_like(winter), saving(**last)]))

    curated(client, winter)

    told_below = [STILL_SILENT, told("no-style-fits", why=reason)]
    assert both_notes(client, winter) == (long, told_below)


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
    monkeypatch.setattr(workbench, ends, 10_000)
    museum_only.answers["/search"] = DOWN
    scripts.append(Script([searching_like(winter), saving()]))

    curated(client, winter)

    assert museum_only.paths.count("/search") == 1
    assert details(client, winter)["artwalls_notes"] == [STILL_SILENT]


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
                then(lambda: sources.set_enabled(museum, False), saving()),
            ]
        )
    )

    curated(client, winter)

    assert museum_only.paths.count("/search") == 1
    assert details(client, winter)["curators_notes"] == "Nothing clear."


def test_the_sentence_is_for_the_works_that_the_source_was_asked_about(
    client: TestClient, scripts: list[Script], winter: str, museum_only: Museum
) -> None:
    """A tool can compare with any work of the user, not only with that of the task."""
    museum_only.answers["/search"] = DOWN
    other = artwork_id(client, "Plain.jpg")
    curator = client.app.state.curator  # type: ignore[attr-defined]

    def told_after(search: Turn) -> list[tuple[ToldCode, ...]]:
        """Return what Artwall tells after a task for each of the works, with the same
        search."""
        added = []
        for work in (winter, other):
            scripts.append(Script([search, saving()]))
            saved = Saved()
            portal = client.portal  # type: ignore[attr-defined]
            task = portal.call(curating_task, curator.library, work, saved)
            portal.call(curator.run, task)
            assert saved.curation is not None
            added.append(saved.curation.artwalls_notes)
        return added

    assert told_after(searching_like(winter)) == [(STILL_SILENT,), ()]
    # Each task searches, and the one for the work asks again.
    assert museum_only.paths.count("/search") == 3
    # Nothing tells which work it was about.
    about_any: Turn = [("search_sources", {"words": "Sisley"})]
    assert told_after(about_any) == [(STILL_SILENT,), (STILL_SILENT,)]
    assert museum_only.paths.count("/search") == 7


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
                [
                    (
                        "search_sources",
                        {"where": "wikiart", "words": "Sisley", "like": winter},
                    )
                ],
                saving(),
            ]
        )
    )

    curated(client, winter)

    assert len(wikiart.asked_for(LOGIN)) - before == (2 if is_temporary else 1)
    silent = [told("sources-silent", sources=["WikiArt"])] if is_temporary else []
    assert details(client, winter)["artwalls_notes"] == silent
