"""Suggesting to combine two entries of a list that show the same name, and keeping both."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import told
from support.artist_names import catalog_of
from support.edit_requests import BLUE_RAY, SUNSET, detail, save
from support.language_requests import speak
from support.list_requests import add, change, id_of, lists, saved_search, search, total
from support.told_codes import refused_fields

OWN = {"tags": "haven", "styles": "Barok", "collections": "Boten"}
ENGLISH = {"tags": "harbour", "styles": "Baroque", "collections": "Boats"}
KINDS = pytest.mark.parametrize("kind", OWN)


@pytest.fixture
def client(client: TestClient) -> Iterator[TestClient]:
    """A user's own style, tag, and collection, beside others that are called so in
    Dutch."""
    add(client, "collections", "Boats")
    speak(client, "nl")
    entry = {"id": id_of(client, "collections", "Boats"), "to": "Boten"}
    client.post("/api/lists/collections/rename", json=entry).raise_for_status()
    speak(client, "en")
    for kind, name in OWN.items():
        add(client, kind, name)
    save(client, {"tags": ["haven"], "style": "Barok", "collections": ["Boten"]})
    others = {"tags": ["harbour"], "style": "Baroque", "collections": ["Boats"]}
    save(client, others, BLUE_RAY)
    speak(client, "nl")
    yield client


def twins(client: TestClient, kind: str) -> list[dict[str, Any]]:
    """Return the two of a list that show the same name, the older first."""
    found = [one for one in lists(client)[kind] if one["name"] == OWN[kind]]
    return sorted(found, key=lambda one: int(one["id"]))


def suggested(client: TestClient) -> dict[int, int]:
    """Return every entry that could be combined, with the older one."""
    return {
        one["id"]: one["combine_into"]
        for entries in lists(client).values()
        for one in entries
        if one["combine_into"] is not None
    }


def keep_both(client: TestClient, kind: str) -> None:
    older, younger = (one["id"] for one in twins(client, kind))
    response = client.post(
        f"/api/lists/{kind}/keep-both", json={"id": younger, "into": older}
    )
    assert response.status_code == 200, response.text
    assert response.json() == lists(client)


@KINDS
def test_two_of_one_name_are_told_apart_and_could_be_combined(
    client: TestClient, kind: str
) -> None:
    older, younger = twins(client, kind)
    assert older["other_name"] == {"name": ENGLISH[kind], "language": "en"}
    assert younger["other_name"] is None
    assert (older["combine_into"], younger["combine_into"]) == (None, older["id"])
    # Collections have no starter list.
    brought = [one["from_starter_list"] for one in (older, younger)]
    assert brought == [kind != "collections", False]


@KINDS
def test_combined_all_works_and_searches_have_the_one_that_stays(
    client: TestClient, kind: str
) -> None:
    older, younger = twins(client, kind)
    if kind == "styles":
        change(client, kind, OWN[kind], description="Goud en licht.")
    for name, one in (("Older", older), ("Younger", younger)):
        search(client, name, **{kind: [f"{prefix(kind)}{OWN[kind]}~{one['id']}"]})
    both = {"id": younger["id"], "into": younger["combine_into"]}

    client.post(f"/api/lists/{kind}/combine", json=both).raise_for_status()

    [left] = twins(client, kind)
    assert (left["id"], left["count"], left["searches"]) == (older["id"], 2, 2)
    assert (left["other_name"], left["combine_into"]) == (None, None)
    assert total(client, **{kind[:-1]: prefix(kind) + OWN[kind]}) == 2
    for name in ("Older", "Younger"):
        assert saved_search(client, name)[kind] == [prefix(kind) + OWN[kind]]
        assert total(client, collection=f"saved-search:{name}") == 2
    speak(client, "en")
    for path in (SUNSET, BLUE_RAY):
        assert ENGLISH[kind] in str(detail(client, path))


def prefix(kind: str) -> str:
    return "sidecar:" if kind == "collections" else ""


@KINDS
def test_kept_apart_they_are_not_suggested_again(client: TestClient, kind: str) -> None:
    """Also after a restart and a switch away and back. The others still are."""
    before = suggested(client)
    younger = twins(client, kind)[1]["id"]

    keep_both(client, kind)

    left = {key: into for key, into in before.items() if key != younger}
    assert suggested(client) == left
    assert len(twins(client, kind)) == 2
    settings = client.app.state.settings  # type: ignore[attr-defined]
    with TestClient(create_app(settings)) as again:
        assert suggested(again) == left
        speak(again, "en")
        assert suggested(again) == {}
        speak(again, "nl")
        assert suggested(again) == left


def say(client: TestClient, entry: dict[str, Any], text: str, language: str) -> None:
    about = {"id": entry["id"], "description": text, "language": language}
    client.patch("/api/lists/tags", json=about).raise_for_status()


def described(client: TestClient, language: str) -> str:
    """Return what the one tag that is left says in a language."""
    speak(client, language)
    name = "haven" if language == "nl" else "harbour"
    [left] = [one for one in lists(client)["tags"] if one["name"] == name]
    return str(left["description"])


@pytest.mark.parametrize("typed_in", ["en", "nl"])
def test_what_a_user_typed_goes_before_what_artwall_brings(
    client: TestClient, typed_in: str
) -> None:
    """Also when that one is older. No translation of Artwall's own hides it."""
    older, younger = twins(client, "tags")
    say(client, younger, "Only our quay.", typed_in)
    both = {"id": younger["id"], "into": older["id"]}
    client.post("/api/lists/tags/combine", json=both).raise_for_status()
    assert described(client, "nl") == "Only our quay."
    in_english = described(client, "en")
    assert (in_english == "Only our quay.") == (typed_in == "en")
    assert in_english


def test_a_text_from_before_artwall_kept_languages_goes_first_too(
    client: TestClient,
) -> None:
    older, younger = twins(client, "tags")
    say(client, younger, "Only our quay.", "nl")
    with catalog_of(client) as connection:
        connection.execute(
            "UPDATE entry_texts SET language = 'und' WHERE text = 'Only our quay.'"
        )
    both = {"id": younger["id"], "into": older["id"]}
    client.post("/api/lists/tags/combine", json=both).raise_for_status()
    assert described(client, "nl") == described(client, "en") == "Only our quay."


def test_of_two_that_a_user_typed_the_older_one_stays(client: TestClient) -> None:
    older, younger = twins(client, "tags")
    say(client, older, "Any quay.", "nl")
    say(client, younger, "Only our quay.", "nl")
    both = {"id": younger["id"], "into": older["id"]}
    client.post("/api/lists/tags/combine", json=both).raise_for_status()
    assert described(client, "nl") == "Any quay."


def test_of_three_each_pair_is_asked_for(client: TestClient) -> None:
    """A third that goes on as one of them brings no question back that was answered."""
    older, younger = (one["id"] for one in twins(client, "tags"))
    keep_both(client, "tags")
    speak(client, "en")
    add(client, "tags", "kade")
    third = id_of(client, "tags", "kade")
    speak(client, "nl")
    assert suggested(client).get(third) is None

    both = {"id": younger, "into": third}
    client.post("/api/lists/tags/combine", json=both).raise_for_status()
    named = client.post("/api/lists/tags/rename", json={"id": third, "to": "haven"})

    assert named.status_code == 409
    assert older not in suggested(client).values()


def test_what_cannot_be_kept_apart_is_refused(client: TestClient) -> None:
    tag = id_of(client, "tags", "winter")
    address = "/api/lists/tags/keep-both"
    itself = client.post(address, json={"id": tag, "into": tag})
    assert refused_fields(itself) == {"into": told("not-accepted")}
    unknown = client.post(address, json={"id": tag, "into": 999_999})
    assert unknown.status_code == 404
    assert unknown.json()["detail"] == told("entry-not-there")


def others(client: TestClient, kind: str, name: str) -> list[str]:
    [found] = [one for one in lists(client)[kind] if one["name"] == name]
    languages: list[str] = found["other_descriptions"]
    return languages


def test_an_entry_tells_which_texts_stay_when_one_is_emptied(
    client: TestClient,
) -> None:
    assert others(client, "tags", "winter") == ["en"]
    emptied = change(client, "tags", "winter", description="")
    [winter] = [one for one in emptied["tags"] if one["name"] == "winter"]
    assert (winter["description"], winter["other_descriptions"]) == ("", ["en"])

    add(client, "tags", "Kade")
    change(client, "tags", "Kade", description="Alleen van ons.")
    assert others(client, "tags", "Kade") == []


def test_the_translations_that_artwall_brings_are_no_news_in_english(
    client: TestClient,
) -> None:
    """Whoever never switched does not know that they are there."""
    speak(client, "en")
    assert others(client, "tags", "winter") == []
    speak(client, "nl")
    change(client, "tags", "winter", description="Sneeuw en ijs.")
    speak(client, "en")
    assert others(client, "tags", "winter") == ["nl"]
