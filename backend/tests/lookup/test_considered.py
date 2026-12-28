"""Looking up an artwork yourself, starting from the results that the Curator
considered."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.record import Candidate
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from support.edit_requests import detail, save
from support.fake_source import Museum
from support.language_requests import speak
from support.lookup_requests import PICTURE_PATH, add_museum, picture
from support.work_texts import titled


def considered(
    client: TestClient, source_id: str, museum: Museum, **changes: Any
) -> str:
    """Let the Curator have considered a result of the museum for the sunset, with
    other details if given."""
    marked = client.put("/api/folders/mark", json={"folder": "Albums", "kind": "art"})
    assert marked.status_code == 200, marked.text
    artwork = detail(client)["id"]
    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    catalog.save_curation(
        artwork,
        Curation(
            "unable-to-match",
            "Not clearly the same.",
            candidates=(
                replace(
                    Candidate(
                        source_id=source_id,
                        source="Museum",
                        title="The Bedroom",
                        artist="Vincent van Gogh",
                        year=1889,
                        style=None,
                        description="His room.",
                        tags=("beds",),
                        picture=f"{museum.base}{PICTURE_PATH}",
                        link="https://museum.example/works/28560",
                        why={"en": "Another room"},
                    ),
                    **changes,
                ),
            ),
        ),
    )
    return str(artwork)


def look_at_considered(client: TestClient, artwork: str) -> dict[str, Any]:
    response = client.post("/api/lookup/considered", json={"id": artwork})
    assert response.status_code == 200, response.text
    found: dict[str, Any] = response.json()
    return found


def test_the_considered_results_come_back_by_source_to_choose_from(
    client: TestClient, museum: Museum
) -> None:
    source_id = add_museum(client, museum)
    museum.answers[PICTURE_PATH] = picture()
    artwork = considered(client, source_id, museum)

    found = look_at_considered(client, artwork)

    [source] = found["sources"]
    assert (source["id"], source["name"]) == (source_id, "Museum")
    [result] = source["results"]
    assert (result["title"], result["artist"], result["year"]) == (
        "The Bedroom",
        "Vincent van Gogh",
        1889,
    )
    assert client.get(result["picture_url"]).status_code == 200
    saved = save(
        client, {"title": "The Bedroom", "found": {"title": result["reference"]}}
    )
    assert saved["origins"]["title"] == {
        "type": "source",
        "name": "Museum",
        "link": "https://museum.example/works/28560",
    }


def test_a_considered_result_has_its_texts_in_every_language(
    client: TestClient, museum: Museum
) -> None:
    """So it follows a switch, on the label and in the lookup, and is taken over in all
    of them."""
    source_id = add_museum(client, museum)
    titles = {"en": "The Bedroom", "nl": "De slaapkamer"}
    names = {"en": "Raphael", "nl": "Rafaël"}
    descriptions = {"nl": "Zijn kamer."}
    artwork = considered(
        client,
        source_id,
        museum,
        artist="Raphael",
        description="Zijn kamer.",
        titles=titles,
        artist_names=names,
        descriptions=descriptions,
    )

    [source] = look_at_considered(client, artwork)["sources"]
    [result] = source["results"]

    assert (result["titles"], result["artist_names"], result["descriptions"]) == (
        titles,
        names,
        descriptions,
    )
    [on_label] = detail(client)["curator_candidates"]
    assert (on_label["title"], on_label["title_language"]) == ("The Bedroom", "en")
    speak(client, "nl")
    [on_label] = detail(client)["curator_candidates"]
    assert (on_label["title"], on_label["artist"]) == ("De slaapkamer", "Rafaël")
    save(client, {"title": "De slaapkamer", "found": {"title": result["reference"]}})
    assert titled(client) == {"und": "Sunset One", **titles}


def test_a_result_from_before_artwall_kept_its_languages_has_one_text(
    client: TestClient, museum: Museum
) -> None:
    """The source tells the language of a museum that only speaks English."""
    artwork = considered(client, add_museum(client, museum), museum, source="The Met")

    [source] = look_at_considered(client, artwork)["sources"]
    [on_label] = detail(client)["curator_candidates"]

    assert source["results"][0]["titles"] == {"und": "The Bedroom"}
    assert (on_label["title"], on_label["title_language"]) == ("The Bedroom", "en")


def test_results_of_a_source_that_is_gone_come_without_their_picture(
    client: TestClient, museum: Museum
) -> None:
    source_id = add_museum(client, museum)
    artwork = considered(client, source_id, museum)
    client.delete(f"/api/sources/{source_id}")

    [source] = look_at_considered(client, artwork)["sources"]

    assert source["name"] == "Museum"
    assert source["results"][0]["picture_url"] is None


def test_a_result_kept_as_not_sharing_its_picture_still_says_so(
    client: TestClient, museum: Museum
) -> None:
    source_id = add_museum(client, museum)
    artwork = considered(
        client, source_id, museum, picture=None, picture_not_shared=True
    )

    [source] = look_at_considered(client, artwork)["sources"]

    [result] = source["results"]
    assert (result["picture_url"], result["picture_not_shared"]) == (None, True)


def test_an_unknown_artwork_is_not_found(client: TestClient) -> None:
    response = client.post("/api/lookup/considered", json={"id": "sha256:0:none.jpg"})

    assert response.status_code == 404
