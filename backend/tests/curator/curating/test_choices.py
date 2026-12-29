"""What the user chose the Curator to look at decides its task: the goal, and the
tools that it gets."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.saving.choices import EVERYTHING, Choices, chosen
from support.curating import curated, details, edit, saving
from support.evidence import evidence_of
from support.list_requests import add
from support.scripted_model import Script

SOURCE_TOOLS = {"search_sources", "list_artist_works", "find_description"}


def test_without_the_details_it_gets_no_tool_to_search_the_sources(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    add(client, "collections", "Harbours and boats")
    script = Script([saving(collections=["Harbours and boats"])])
    scripts.append(script)

    curated(client, signac, chosen(["collections"], again=False))

    assert not SOURCE_TOOLS & set(script.offered[0])
    assert details(client, signac)["collections"] == ["Harbours and boats"]


def test_its_goal_and_request_say_what_to_look_at_and_how(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    lists_only, details_missing = Script([saving()]), Script([saving()])
    scripts.extend([lists_only, details_missing])

    curated(client, signac, chosen(["style", "tags"], again=True))
    curated(client, signac, chosen(["details"], again=False))

    goal = lists_only.instructions[0] or ""
    assert "search" not in goal
    assert "Do not look the work up" in goal
    asked = str(lists_only.first_request())
    assert "Look only at the style and tags of the work." in asked
    assert "Choose them all again" in asked
    asked = str(details_missing.first_request())
    assert "Look only at the details from the sources" in asked
    assert "Only fill in what is missing" in asked


def test_its_goal_says_what_stays(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    add(client, "collections", "Harbours and boats")
    everything, lists_only = Script([saving()]), Script([saving()])
    scripts.extend([everything, lists_only])

    curated(client, signac)
    curated(client, signac, chosen(["style", "tags"], again=True))

    names_stay = "The {} that the file or the user gave the work always stay."
    for script, names in ((everything, "tags and collections"), (lists_only, "tags")):
        goal = script.instructions[0] or ""
        assert names_stay.format(names) in goal
        assert "“may_change” names what you can change. All else stays as it is" in goal


@pytest.mark.parametrize(
    ("changes", "choices", "may_change"),
    [
        ({}, EVERYTHING, "title artist year description style tags collections"),
        (
            {"title": "Mine", "description": None, "style": "Cubism"},
            EVERYTHING,
            "artist year tags collections",
        ),
        (
            {"artist": "Mine"},
            chosen(["details", "style"], again=False),
            "year description style",
        ),
        ({}, chosen(["tags"], again=False), "tags"),
    ],
    ids=["everything", "but for the user's", "only what is missing", "tags"],
)
def test_the_evidence_tells_what_it_can_change_by_the_rules_of_saving(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    changes: dict[str, str | None],
    choices: Choices,
    may_change: str,
) -> None:
    add(client, "collections", "Harbours and boats")
    if "description" in changes:  # It can only be cleared when there is one.
        edit(client, signac, {"description": "Mine."})
    if changes:
        edit(client, signac, changes)
    script = Script([saving()])
    scripts.append(script)

    curated(client, signac, choices)

    assert evidence_of(script)["may_change"] == may_change.split()
