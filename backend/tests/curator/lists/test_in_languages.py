"""What the Curator suggests for the lists while Artwall is in another language, and what
it hears of what it suggested before."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.suggested_before import BEFORE
from support.curating import curated, details, saving
from support.curator_runs import artwork_id, only_sources
from support.evidence import request_of
from support.language_requests import speak
from support.list_requests import change, lists, names, remove
from support.list_requests import entry as listed
from support.proposing import (
    LOOK_AT_SIGNAC,
    confirmed,
    finished,
    proposal,
    proposing,
    start,
    waiting,
)
from support.scripted_model import Script

IN_ENGLISH = "The works that are painted with small dots, and not with the brush."
IN_DUTCH = "De werken die met kleine stippen zijn gemaakt, en niet met de kwast."


@pytest.fixture(autouse=True)
def without_sources(client: TestClient) -> None:
    """Curating a work would search them."""
    only_sources(client)


def proposed(name: str, about: str = "Werken met stippen.") -> dict[str, str]:
    return {"name": name, "what_belongs_here": about, "reason": "Uit de map Signac"}


def propose(client: TestClient, scripts: list[Script], *turns: Any) -> Script:
    """Have the Curator propose lists, once for each of these lists of styles."""
    script = Script([LOOK_AT_SIGNAC, *(proposing(styles=one) for one in turns)])
    scripts.append(script)
    start(client)
    finished(client)
    return script


def suggest(client: TestClient, scripts: list[Script], *tags: str) -> Script:
    """Curate a work, and suggest these tags for it."""
    script = Script([saving(new_tags=list(tags))])
    scripts.append(script)
    curated(client, artwork_id(client, "Die Welle.jpg"))
    return script


def suggestions(client: TestClient) -> dict[str, str]:
    """Return the tags that wait, each with its language."""
    waits = proposal(client)["suggestions"]["tags"]
    return {one["name"]: one["language"] for one in waits}


def dismiss(client: TestClient, name: str) -> None:
    client.delete(
        "/api/lists/suggestions/tags", params={"name": name}
    ).raise_for_status()


def told_before(script: Script) -> dict[str, Any] | None:
    """Return what the model was told of earlier suggestions, or nothing."""
    _, found, after = request_of(script).partition(f"{BEFORE}\n")
    if not found:
        return None
    told: dict[str, Any] = json.loads(after.partition("\n\n")[0])
    return told


def test_a_proposal_is_asked_for_and_kept_in_the_chosen_language(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")

    script = propose(client, scripts, [proposed("Stippen", IN_DUTCH)])

    goal = script.instructions[0] or ""
    assert "the reasons in Dutch, also when" in goal
    assert "“ik” and “je”, never “u”" in goal
    assert "in_another_language" not in script.answers[1]
    found = proposal(client)["proposal"]
    assert found["language"] == "nl"
    assert [one["language"] for one in found["styles"]] == ["nl"]


def test_a_proposal_is_in_the_language_in_which_it_began(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    script = Script(
        [LOOK_AT_SIGNAC, proposing(styles=[proposed("Baroque")])], hold_before=1
    )
    scripts.append(script)
    start(client)
    assert script.held.wait(10)

    speak(client, "en")
    script.gate.set()
    finished(client)

    found = proposal(client)["proposal"]
    assert (found["language"], found["styles"][0]["name"]) == ("nl", "Barok")


def test_entries_in_another_language_are_asked_for_once_more_and_then_kept(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    english = [proposed("Dots", IN_ENGLISH), proposed("Licht", IN_DUTCH)]

    script = propose(client, scripts, english, english)

    first, second = script.answers[1:]
    assert first["accepted"]
    assert first["in_another_language"] == (
        "Write these entries in Dutch, and propose the complete lists again: “Dots”."
    )
    assert "in_another_language" not in second
    entries = proposal(client)["proposal"]["styles"]
    assert [(one["name"], one["language"]) for one in entries] == [
        ("Dots", "en"),
        ("Licht", "nl"),
    ]

    found = confirmed(
        client,
        styles=[{key: one[key] for key in ("name", "description")} for one in entries],
    )

    assert listed(found, "styles", "Dots")["language"] == "en"
    assert listed(found, "styles", "Dots")["description_language"] == "en"
    assert listed(found, "styles", "Licht")["language"] is None


def test_what_a_user_changed_of_such_an_entry_is_in_the_language_of_the_proposal(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    english = [proposed("Dots", IN_ENGLISH)]
    propose(client, scripts, english, english)

    found = confirmed(client, styles=[{"name": "Dots", "description": "Stippen."}])

    assert listed(found, "styles", "Dots")["description_language"] is None


def test_a_suggestion_keeps_its_language_until_it_is_added(
    client: TestClient, scripts: list[Script]
) -> None:
    suggest(client, scripts, "Dots: Painted in small dots.")
    speak(client, "nl")
    suggest(client, scripts, "Golven: De zee in beweging.")
    assert suggestions(client) == {"Dots": "en", "Golven": "nl"}

    for name in ("Dots", "Golven"):
        added = client.post("/api/lists/suggestions/tags", json={"name": name})
        assert added.status_code == 200, added.text

    found = lists(client)
    assert listed(found, "tags", "Dots")["language"] == "en"
    assert listed(found, "tags", "Golven")["language"] is None
    welle = details(client, artwork_id(client, "Die Welle.jpg"))
    assert {"Dots", "Golven"} <= set(welle["tags"])


@pytest.mark.parametrize(
    ("first", "then"), [("harbour", "haven"), ("haven", "harbour")]
)
def test_a_starter_entry_that_was_dismissed_stays_so_in_every_language(
    client: TestClient, scripts: list[Script], first: str, then: str
) -> None:
    remove(client, "tags", "harbour")
    suggest(client, scripts, f"{first}: Ships at a quay.")
    assert list(suggestions(client)) == [first]
    dismiss(client, first)
    speak(client, "nl")

    suggest(client, scripts, f"{then}: Schepen aan een kade.")
    waiting(client)
    confirmed(client, tags=["zee"])
    scripts.append(Script([LOOK_AT_SIGNAC, proposing(tags=[proposed(then)])]))
    start(client)
    ended = finished(client)["ended"]

    assert ended["message"]["code"] == "lists-nothing-new"
    assert suggestions(client) == {}


def test_a_starter_entry_that_waits_gets_the_works_under_its_other_name(
    client: TestClient, scripts: list[Script]
) -> None:
    remove(client, "tags", "harbour")
    suggest(client, scripts, "harbour: Ships at a quay.")
    speak(client, "nl")
    scripts.append(Script([saving(new_tags=["haven: Schepen aan een kade."])]))
    curated(client, artwork_id(client, "Paul Signac - La Rochelle.jpg"))

    [harbour] = proposal(client)["suggestions"]["tags"]

    assert (harbour["name"], harbour["works"]) == ("harbour", 2)


def test_the_curator_hears_what_it_suggested_in_another_language(
    client: TestClient, scripts: list[Script]
) -> None:
    script = suggest(client, scripts, "Dots: Painted in dots.", "Waves: The sea.")
    assert told_before(script) is None
    dismiss(client, "Dots")
    # In the same language, Artwall itself knows the name again.
    assert told_before(suggest(client, scripts, "Dots: Painted in dots.")) is None
    speak(client, "nl")

    script = suggest(client, scripts, "Wolken: Een lucht vol wolken.")
    before = {"waits": {"tags": ["Waves"]}, "dismissed": {"tags": ["Dots"]}}

    assert told_before(script) == before
    proposing_script = propose(client, scripts, [])
    assert json.dumps(before) in str(proposing_script.first_request())
    speak(client, "en")
    assert told_before(suggest(client, scripts)) == {"waits": {"tags": ["Wolken"]}}


def test_the_curator_reads_what_an_outdated_sentence_was_made_from(
    client: TestClient, scripts: list[Script]
) -> None:
    changed = "Ships that lie still."
    change(client, "tags", "harbour", description=changed)
    speak(client, "nl")
    assert listed(lists(client), "tags", "haven")["description"].startswith("Schepen")

    curating = suggest(client, scripts)
    reading = Script([[("read_lists", {})]])
    scripts.append(reading)
    start(client)
    finished(client)

    [brought] = [one for one in _tags_in(curating) if one["name"] == "haven"]
    assert brought["what_belongs_here"] == changed
    [read] = [one for one in reading.answers[0]["tags"] if one["name"] == "haven"]
    assert read["what_belongs_here"] == changed
    boats = next(one for one in _tags_in(curating) if one["name"] == "boten")
    assert boats["what_belongs_here"].startswith("Boten of schepen")
    assert "haven" in names(lists(client), "tags")


def _tags_in(script: Script) -> list[dict[str, str]]:
    start_of_lists = request_of(script).index('{"styles"')
    found: dict[str, Any] = json.loads(
        request_of(script)[start_of_lists:].partition("\n\n")[0]
    )
    tags: list[dict[str, str]] = found["tags"]
    return tags
