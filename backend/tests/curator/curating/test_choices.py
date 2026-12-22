"""What the user chose the Curator to look at decides its task: the goal, and the
tools that it gets."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from support.curating import curated, details, saving
from support.list_requests import add
from support.scripted_model import Script

SOURCE_TOOLS = {"search_sources", "look_at_found_picture"}


def test_without_the_details_it_gets_no_tool_to_search_the_sources(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    add(client, "collections", "Harbours and boats")
    script = Script([saving(signac, collections=["Harbours and boats"])])
    scripts.append(script)

    curated(client, signac, chosen(["collections"], again=False))

    assert not SOURCE_TOOLS & set(script.offered[0])
    assert details(client, signac)["collections"] == ["Harbours and boats"]


def test_its_goal_and_request_say_what_to_look_at_and_how(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    lists_only, details_missing = Script([saving(signac)]), Script([saving(signac)])
    scripts.extend([lists_only, details_missing])

    curated(client, signac, chosen(["style", "tags"], again=True))
    curated(client, signac, chosen(["details"], again=False))

    goal = lists_only.instructions[0] or ""
    assert "Search the sources" not in goal
    assert "Do not look the works up" in goal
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
    everything, lists_only = Script([saving(signac)]), Script([saving(signac)])
    scripts.extend([everything, lists_only])

    curated(client, signac)
    curated(client, signac, chosen(["style", "tags"], again=True))

    names_stay = "You can add {}, but never take off those from the file or the user"
    description_stays = "A description from the file or the user always stays"
    goal = everything.instructions[0] or ""
    assert description_stays in goal
    assert "do not look for another" in goal
    assert names_stay.format("tags and collections") in goal
    goal = lists_only.instructions[0] or ""
    assert names_stay.format("tags") in goal
    assert description_stays not in goal
