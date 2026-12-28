"""Confirming the lists that the Curator proposed, and its later suggestions."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.artworks.starter_lists import starter_entries
from artwall.core.codes import told
from support.edit_requests import save
from support.list_requests import add, change, entry, lists, names, rename, search
from support.proposing import chosen, confirmed, proposal, waiting


def test_confirming_replaces_the_lists_with_the_proposal(client: TestClient) -> None:
    """What the user kept, with what they wrote; the proposal is done with."""
    waiting(client, styles=["Impressionism", "Pointillism"], tags=["harbour"])

    found = confirmed(
        client,
        styles=[
            "Impressionism",
            {"name": "Dotted paintings", "description": "Dots of pure colour."},
        ],
        tags=["harbour", "sailing boats"],
    )

    assert names(found, "styles") == ["Dotted paintings", "Impressionism"]
    assert names(found, "tags") == ["harbour", "sailing boats"]
    assert names(found, "collections") == []
    assert entry(found, "styles", "Dotted paintings") == {
        "name": "Dotted paintings",
        "language": None,
        "description_language": None,
        "other_descriptions": [],
        "other_name": None,
        "combine_into": None,
        "from_starter_list": False,
        "description": "Dots of pure colour.",
        "curator_may_use": True,
        "from_files": False,
        "count": 0,
        "searches": 0,
    }
    assert entry(found, "styles", "Impressionism")["description"] == (
        "Works of Impressionism."
    )
    assert found == lists(client)
    assert proposal(client)["proposal"] is None


def test_confirming_keeps_what_works_have_and_what_the_user_made_or_changed(
    client: TestClient,
) -> None:
    """The user's entries also keep what they say."""
    save(client, {"style": "Cubism", "tags": ["evening"]})
    add(client, "tags", "Picnics")
    change(client, "styles", "Baroque", description="Rubens, mostly.")
    change(client, "tags", "snow", curator_may_use=False)
    rename(client, "tags", "winter", "Winter light")
    search(client, "Pop art", styles=["Pop Art"])
    waiting(client, styles=["Baroque"], tags=["harbour"])

    found = confirmed(client, styles=["Baroque"], tags=["harbour"])

    assert names(found, "styles") == ["Baroque", "Cubism", "Pop Art"]
    assert names(found, "tags") == [
        "evening",
        "harbour",
        "Picnics",
        "snow",
        "Winter light",
    ]
    assert entry(found, "styles", "Baroque")["description"] == "Rubens, mostly."


def test_before_confirming_the_user_learns_what_it_changes(client: TestClient) -> None:
    """Nothing changes yet."""
    save(client, {"style": "Cubism"})
    add(client, "styles", "Tonalism")
    waiting(client, styles=["Impressionism", "Pointillism"])
    before = lists(client)
    starter_styles = len(starter_entries()["style"])
    starter_tags = len(starter_entries()["tag"])

    response = client.post(
        "/api/lists/proposal/changes",
        json=chosen({"styles": ["Impressionism", "Pointillism"]}),
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "added": 1,
        "described": 1,
        "removed": starter_styles - 2 + starter_tags,
        "kept_used": 1,
        "kept_yours": 1,
    }
    assert lists(client) == before


def test_a_user_can_go_on_with_their_lists_in_place_of_the_proposal(
    client: TestClient,
) -> None:
    waiting(client, styles=["Pointillism"])
    before = lists(client)

    response = client.delete("/api/lists/proposal")

    assert response.status_code == 204
    assert proposal(client)["proposal"] is None
    assert lists(client) == before


def suggesting(client: TestClient, **lists: list[str]) -> None:
    """Confirm the first proposal, and let a later one suggest."""
    waiting(client)
    confirmed(client, **{name: [] for name in ("styles", "tags", "collections")})
    waiting(client, **lists)


def test_a_user_adds_a_suggestion_to_the_lists(client: TestClient) -> None:
    suggesting(client, styles=["Tonalism"], tags=["harbour"])

    response = client.post("/api/lists/suggestions/styles", json={"name": "tonalism"})

    assert response.status_code == 200, response.text
    assert entry(response.json(), "styles", "Tonalism")["description"] == (
        "Works of Tonalism."
    )
    assert response.json() == lists(client)
    assert [one["name"] for one in proposal(client)["suggestions"]["tags"]] == [
        "harbour"
    ]
    assert proposal(client)["suggestions"]["styles"] == []


def test_a_dismissed_suggestion_is_not_suggested_again(client: TestClient) -> None:
    suggesting(client, styles=["Tonalism"])
    before = lists(client)

    response = client.delete(
        "/api/lists/suggestions/styles", params={"name": "Tonalism"}
    )
    waiting(client, styles=["Tonalism"])

    assert response.status_code == 204
    assert proposal(client)["suggestions"]["styles"] == []
    assert lists(client) == before


def test_only_a_proposal_that_waits_can_be_confirmed(client: TestClient) -> None:
    """Such as one that was confirmed already, in another window."""
    waiting(client, styles=["Pointillism"])
    confirmed(client, styles=["Pointillism"])
    before = lists(client)

    response = client.post("/api/lists/proposal/confirm", json=chosen({}))

    assert response.status_code == 409
    assert response.json()["detail"] == told("no-lists-suggested")
    assert lists(client) == before


def test_the_user_learns_that_their_own_entries_keep_their_words(
    client: TestClient,
) -> None:
    add(client, "tags", "Picnics")
    waiting(client, tags=["Picnics"])

    response = client.post(
        "/api/lists/proposal/changes",
        json=chosen({"tags": [{"name": "Picnics", "description": "Food outdoors."}]}),
    )

    assert response.json()["described"] == 0
    assert response.json()["kept_yours"] == 1
