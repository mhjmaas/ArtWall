"""New styles, tags, and collections that the Curator suggests while curating."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.curating import curated, details, edit, saving
from support.curator_runs import artwork_id
from support.list_requests import change, names
from support.scripted_model import Script

POINTILLISM = {
    "list": "style",
    "name": "Pointillism",
    "what_belongs_here": "Painted in small dots of pure colour.",
}


def suggestions(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/lists/proposal")
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()["suggestions"]
    return found


def suggesting(client: TestClient, scripts: list[Script], *files: str) -> list[str]:
    """Curate the works, and suggest Pointillism and a tag for each."""
    works = [artwork_id(client, file) for file in files]
    for work in works:
        script = Script(
            [
                saving(
                    work,
                    style=None,
                    why_no_style="Its dots are none of these.",
                    tags=None,
                    suggestions=[
                        POINTILLISM,
                        {"list": "tag", "name": "Dots", "what_belongs_here": "Dots."},
                    ],
                )
            ]
        )
        scripts.append(script)
        curated(client, work)
    return works


def test_a_suggestion_waits_on_the_lists_with_its_number_of_works(
    client: TestClient, scripts: list[Script]
) -> None:
    suggesting(client, scripts, "Paul Signac - La Rochelle.jpg", "Die Welle.jpg")

    waiting = suggestions(client)
    assert [
        (one["name"], one["description"], one["works"]) for one in waiting["styles"]
    ] == [("Pointillism", "Painted in small dots of pure colour.", 2)]
    assert [(one["name"], one["works"]) for one in waiting["tags"]] == [("Dots", 2)]


def test_adding_a_suggestion_gives_it_to_those_works(
    client: TestClient, scripts: list[Script]
) -> None:
    signac, welle = suggesting(
        client, scripts, "Paul Signac - La Rochelle.jpg", "Die Welle.jpg"
    )
    client.patch(f"/api/art/{welle}", json={"style": "Impressionism"})

    added = client.post("/api/lists/suggestions/styles", json={"name": "Pointillism"})
    client.post("/api/lists/suggestions/tags", json={"name": "Dots"})

    assert added.status_code == 200, added.text
    assert "Pointillism" in names(added.json(), "styles")
    work = details(client, signac)
    assert work["style"] == "Pointillism"
    assert work["origins"]["style"] == {"type": "curator"}
    assert work["tags"] == ["Dots"]
    assert details(client, welle)["style"] == "Impressionism"
    assert details(client, welle)["tags"] == ["Dots"]


def test_a_style_that_the_user_cleared_stays_empty_when_a_suggestion_is_added(
    client: TestClient, scripts: list[Script]
) -> None:
    (signac,) = suggesting(client, scripts, "Paul Signac - La Rochelle.jpg")
    edit(client, signac, {"style": "Impressionism"})
    edit(client, signac, {"style": None})

    client.post("/api/lists/suggestions/styles", json={"name": "Pointillism"})

    assert details(client, signac)["style"] is None


def test_a_dismissed_suggestion_is_not_made_again(
    client: TestClient, scripts: list[Script]
) -> None:
    suggesting(client, scripts, "Paul Signac - La Rochelle.jpg")
    client.delete("/api/lists/suggestions/styles", params={"name": "Pointillism"})

    suggesting(client, scripts, "Die Welle.jpg")

    assert suggestions(client)["styles"] == []


def test_an_entry_that_the_lists_have_is_chosen_and_not_suggested(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script(
        [
            saving(
                signac,
                suggestions=[{**POINTILLISM, "name": "neo-impressionism"}],
            )
        ]
    )
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0]["problem"] == (
        "Your styles have “Neo-Impressionism” already. Choose it instead."
    )


def test_an_entry_that_is_switched_off_is_not_to_be_chosen_nor_suggested(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    """The task does not tell the Curator of it."""
    change(client, "styles", name="Neo-Impressionism", curator_may_use=False)
    suggesting_it = saving(
        signac, suggestions=[{**POINTILLISM, "name": "Neo-Impressionism"}]
    )
    script = Script([suggesting_it])
    scripts.append(script)

    curated(client, signac)

    assert script.answers[0]["problem"] == (
        "Your styles have “Neo-Impressionism” already. You may not use it, so leave it"
        " out."
    )
