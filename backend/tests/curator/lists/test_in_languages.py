"""What the Curator suggests for the lists while Artwall is in another language."""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.curator_runs import only_sources
from support.evidence import request_of
from support.language_requests import speak
from support.list_requests import change, lists, names
from support.list_requests import entry as listed
from support.proposing import (
    LOOK_AT_SIGNAC,
    confirmed,
    finished,
    proposal,
    proposing,
    start,
)
from support.scripted_model import Script
from support.suggesting import IN_DUTCH, IN_ENGLISH, propose, proposed, suggest


@pytest.fixture(autouse=True)
def without_sources(client: TestClient) -> None:
    """Curating a work would search them."""
    only_sources(client)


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


def test_a_reason_in_another_language_says_nothing_of_the_entry(
    client: TestClient, scripts: list[Script]
) -> None:
    """Nor does it make the sentence that Artwall brings an English one."""
    client.delete("/api/lists/styles/unused").raise_for_status()
    speak(client, "nl")
    reason = "It is in the folder of the painter, and in many of the others."
    given = [
        {"name": "Baroque", "reason": reason},
        {**proposed("Stippen", "Werken met kleine stippen."), "reason": reason},
    ]

    script = propose(client, scripts, given, given)

    assert "“Barok”, “Stippen”" in script.answers[1]["in_another_language"]
    entries = proposal(client)["proposal"]["styles"]
    assert [(one["language"], one["reason_language"]) for one in entries] == [
        ("nl", "en"),
        ("nl", "en"),
    ]
    confirmed(
        client,
        styles=[{key: one[key] for key in ("name", "description")} for one in entries],
    )
    speak(client, "en")
    baroque = listed(lists(client), "styles", "Baroque")
    assert baroque["description"].startswith("Dramatic light")


def test_one_sentence_of_an_entry_in_another_language_is_noticed(
    client: TestClient, scripts: list[Script]
) -> None:
    speak(client, "nl")
    mixed = [proposed("Stippen", f"{IN_DUTCH} {IN_ENGLISH}")]

    script = propose(client, scripts, mixed)

    assert "“Stippen”" in script.answers[1]["in_another_language"]
    assert proposal(client)["proposal"]["styles"][0]["language"] == "nl"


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
