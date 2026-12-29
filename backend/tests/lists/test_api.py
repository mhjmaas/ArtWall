"""The entries of the lists of styles, tags, and collections, through the API."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.client import ClientFactory
from support.edit_requests import detail, save
from support.files import describe_sunset
from support.list_requests import (
    add,
    alphabetical,
    change,
    entry,
    id_of,
    lists,
    names,
    remove,
)
from support.told_codes import refused_fields


def test_artwall_starts_with_styles_and_tags_but_no_collections(
    client: TestClient,
) -> None:
    """Each starter entry says in a sentence what belongs in it."""
    found = lists(client)

    assert 38 <= len(found["styles"]) <= 45
    assert 55 <= len(found["tags"]) <= 65
    assert found["collections"] == []
    assert entry(found, "styles", "Impressionism") == {
        "name": "Impressionism",
        "language": None,
        "description_language": None,
        "other_descriptions": [],
        "other_name": None,
        "combine_into": None,
        "from_starter_list": True,
        "description": "Quick, visible brushwork, everyday scenes and changing light,"
        " mostly in France from about 1860 to 1890.",
        "curator_may_use": True,
        "from_files": False,
        "count": 0,
        "searches": 0,
    }
    for one in [*found["styles"], *found["tags"]]:
        assert one["description"].endswith("."), one
    assert {"landscape", "harbour", "evening", "oil", "watercolour"} <= set(
        names(found, "tags")
    )
    assert names(found, "styles") == alphabetical(names(found, "styles"))


def test_names_saved_in_the_edit_form_join_the_lists(client: TestClient) -> None:
    """They are the user's, so the Curator may use them; spellings are the list's."""
    save(
        client,
        {
            "style": "Impressionism",
            "tags": ["Landscape", "Picnics"],
            "collections": ["Quiet Evenings"],
        },
    )

    found = lists(client)
    assert entry(found, "tags", "Picnics") == {
        "name": "Picnics",
        "language": None,
        "description_language": None,
        "other_descriptions": [],
        "other_name": None,
        "combine_into": None,
        "from_starter_list": False,
        "description": "",
        "curator_may_use": True,
        "from_files": False,
        "count": 1,
        "searches": 0,
    }
    assert entry(found, "tags", "landscape")["count"] == 1
    assert "Landscape" not in names(found, "tags")
    assert entry(found, "collections", "Quiet Evenings")["count"] == 1
    assert entry(found, "styles", "Impressionism")["count"] == 1
    assert detail(client)["tags"] == ["landscape", "Picnics"]


def test_names_from_files_start_switched_off(
    client_factory: ClientFactory, art_root: Path
) -> None:
    """Names in sidecars and keywords are marked; those like a starter entry are it."""
    describe_sunset(art_root, tags=["Harbour", "Guest picks"], collections=["Hall"])
    with client_factory() as client:
        found = lists(client)

    assert entry(found, "tags", "Guest picks") == {
        "name": "Guest picks",
        "language": None,
        "description_language": None,
        "other_descriptions": [],
        "other_name": None,
        "combine_into": None,
        "from_starter_list": False,
        "description": "",
        "curator_may_use": False,
        "from_files": True,
        "count": 1,
        "searches": 0,
    }
    assert entry(found, "collections", "Hall")["from_files"] is True
    harbour = entry(found, "tags", "harbour")
    assert (harbour["from_files"], harbour["curator_may_use"]) == (False, True)
    assert harbour["count"] == 1


def test_an_entry_can_be_added_without_any_artwork(client: TestClient) -> None:
    """The edit form offers it at once, while the filters show only used names."""
    found = add(client, "styles", "  Tonalism ")
    assert entry(found, "styles", "Tonalism")["curator_may_use"] is True
    add(client, "tags", "Quiet harbours")
    add(client, "collections", "Guest Room")

    options = client.get("/api/art/options").json()
    assert "Tonalism" in [one["name"] for one in options["style_choices"]]
    assert "Quiet harbours" in [one["name"] for one in options["tag_choices"]]
    assert options["collection_choices"] == [{"name": "Guest Room", "also_called": {}}]
    assert "Quiet harbours" not in {tag["name"] for tag in options["tags"]}


def test_an_entry_that_is_there_is_not_added_again(client: TestClient) -> None:
    """Names that only differ in letter case or spaces are the same entry."""
    response = client.post("/api/lists/styles", json={"name": "IMPRESSIONISM "})
    assert response.status_code == 409
    assert response.json()["detail"] == told("style-exists", name="Impressionism")

    for name, problem in (
        ("", told("name-missing")),
        ("   ", told("name-missing")),
        ("x" * 101, told("text-too-long", most=100)),
    ):
        response = client.post("/api/lists/tags", json={"name": name})
        assert refused_fields(response) == {"name": problem}
    response = client.post("/api/lists/moods", json={"name": "calm"})
    assert response.status_code == 404
    assert response.json()["detail"] == told("list-not-there")


def test_an_entry_says_what_belongs_there_and_whether_the_curator_may_use_it(
    client: TestClient,
) -> None:
    snapshot = client.get("/api/art").json()["snapshot"]
    change(
        client,
        "tags",
        "Evening",
        description="  Dusk or night,\r\noutdoors. ",
        curator_may_use=False,
    )
    found = change(client, "tags", "evening", description="")

    evening = entry(found, "tags", "evening")
    assert (evening["description"], evening["curator_may_use"]) == ("", False)
    found = change(client, "tags", "evening", description="Dusk.\nOutdoors.")
    assert entry(found, "tags", "evening")["description"] == "Dusk.\nOutdoors."
    found = change(client, "tags", "evening", description=None)
    assert entry(found, "tags", "evening")["description"] == "Dusk.\nOutdoors."
    # Nothing that artworks show changed.
    assert client.get("/api/art").json()["snapshot"] == snapshot

    response = client.patch("/api/lists/tags", json={"id": 0, "description": ""})
    assert response.status_code == 404
    assert response.json()["detail"] == told("entry-not-there")
    response = client.patch(
        "/api/lists/tags",
        json={"id": id_of(client, "tags", "evening"), "description": "x" * 2001},
    )
    assert refused_fields(response) == {
        "description": told("text-too-long", most=2_000)
    }


def test_starting_from_scratch_and_bringing_back_the_starter_lists(
    client: TestClient,
) -> None:
    """Entries that works have stay; what the user changed stays as they left it."""
    save(client, {"tags": ["evening", "Picnics"], "style": "Realism"})
    add(client, "tags", "Kites")
    change(client, "tags", "evening", description="Only dusk.")
    starter_tags = len(lists(client)["tags"]) - 2

    response = client.delete("/api/lists/tags/unused")
    assert response.status_code == 200, response.text
    assert names(response.json(), "tags") == ["evening", "Picnics"]
    assert len(response.json()["styles"]) > 30
    response = client.delete("/api/lists/styles/unused")
    assert names(response.json(), "styles") == ["Realism"]
    remove(client, "tags", "Picnics")

    response = client.post("/api/lists/starter")
    assert response.status_code == 200, response.text
    found = response.json()
    assert found == lists(client)
    assert len(found["tags"]) == starter_tags
    assert entry(found, "tags", "evening")["description"] == "Only dusk."
    assert entry(found, "tags", "night")["description"].startswith("After dark")
    assert {"Kites", "Picnics"}.isdisjoint(names(found, "tags"))
    assert "Impressionism" in names(found, "styles")
