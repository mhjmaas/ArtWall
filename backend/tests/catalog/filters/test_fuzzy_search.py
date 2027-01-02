"""Fuzzy matching in the search box: a misspelled word still finds the right works, and a
word that is spelled right finds only its own."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.filters.active import NO_FILTERS, ActiveFilters, filter_condition
from artwall.catalog.filters.spellings import alike_words
from artwall.catalog.store import Catalog
from support.edit_requests import BLUE_RAY, SUNSET, save

DAWN = "Albums/Dawn.jpg"


def found(client: TestClient, **params: object) -> list[str]:
    """Return the paths of the works that match, in the order of the wall."""
    answer = client.get("/api/art", params=params)
    assert answer.status_code == 200, answer.text
    return [one["relative_path"] for one in answer.json()["items"]]


@pytest.mark.parametrize(
    "words",
    [
        "renour",
        # A part of a name with a hyphen, and all of it.
        "augste",
        "pierre-augste",
        # Beside a word that is spelled right, and beside another one that is not.
        "renour moulin",
        "renour mouiln",
    ],
)
def test_a_misspelled_word_finds_the_work(client: TestClient, words: str) -> None:
    save(client, {"artist": "Pierre-Auguste Renoir", "title": "Bal du moulin"})

    assert found(client, q=words) == [SUNSET]


@pytest.mark.parametrize("title", ["Sunset over the harbor", "Sunset, harbor"])
def test_misspelled_title_word_finds_its_work(client: TestClient, title: str) -> None:
    save(client, {"title": title}, DAWN)

    assert DAWN in found(client, q="sunest")
    assert found(client, q="harbr") == [DAWN]


def test_a_misspelled_word_finds_a_folder_and_a_file(client: TestClient) -> None:
    """As the paths of the files are found when they are spelled right."""
    save(client, {"title": "Untitled"}, BLUE_RAY)

    assert found(client, q="nestde") == [BLUE_RAY]
    assert len(found(client, q="albmus")) == 3


def test_a_part_of_a_name_still_finds_its_works(client: TestClient) -> None:
    """A short part of a name finds the works too, as it did before fuzzy matching."""
    save(client, {"artist": "Pierre-Auguste Renoir", "title": "Bal du moulin"})

    assert found(client, q="noi") == [SUNSET]


def test_a_word_that_something_has_finds_nothing_that_is_only_like_it(
    client: TestClient,
) -> None:
    save(client, {"artist": "Claude Monet", "title": "The Horse"}, SUNSET)
    save(client, {"artist": "Edouard Manet", "title": "The House"}, DAWN)

    assert found(client, q="monet") == [SUNSET]
    assert found(client, q="manet") == [DAWN]
    assert found(client, q="horse") == [SUNSET]
    # Both are only like this one.
    assert set(found(client, q="minet")) == {SUNSET, DAWN}
    # The filters do not change what is spelled right.
    assert found(client, q="monet", artist="Edouard Manet") == []


def test_a_name_in_a_list_is_spelled_right_too(client: TestClient) -> None:
    """The drawer finds the tag, so the wall does not go on to something else."""
    save(client, {"title": "Harbor", "tags": ["Harbour"]}, SUNSET)

    assert found(client, q="harbour") == []


def test_each_digit_of_a_number_counts(client: TestClient) -> None:
    save(client, {"title": "1889"})

    assert found(client, q="1889") == [SUNSET]
    assert found(client, q="1888") == []


def test_an_edit_changes_what_is_spelled_right(client: TestClient) -> None:
    save(client, {"artist": "Edouard Manet"}, DAWN)
    assert found(client, q="monet") == [DAWN]

    save(client, {"artist": "Claude Monet"}, SUNSET)
    assert found(client, q="monet") == [SUNSET]


def test_an_edit_adds_what_a_misspelled_word_can_find(client: TestClient) -> None:
    assert found(client, q="kandinksy") == []

    save(client, {"artist": "Wassily Kandinsky"})
    assert found(client, q="kandinksy") == [SUNSET]


@pytest.mark.parametrize(
    ("word", "other"),
    [
        ("art", "arts"),
        ("watchde", "watch"),
        ("1888", "1889"),
        ("monet", "money box"),
        ("rivre", "winter"),
    ],
)
def test_words_that_are_not_alike(word: str, other: str) -> None:
    assert alike_words(word, [other]) == ()


def test_the_words_of_the_art_are_only_read_for_a_misspelled_one_and_once(
    client: TestClient,
) -> None:
    """Reading them takes long with much art, and every page of the wall filters."""
    catalog: Catalog = client.app.state.catalog  # type: ignore[attr-defined]
    ran: list[str] = []

    def filter_by(filters: ActiveFilters) -> list[str]:
        """Return what goes through the texts of all art."""
        ran.clear()
        with catalog.connect() as connection:
            connection.set_trace_callback(ran.append)
            filter_condition(connection, filters, catalog.saved_searches)
        return [one for one in ran if "search_" in one and "instr" not in one]

    assert filter_by(NO_FILTERS) == []
    assert not any("search_" in one for one in ran)
    assert filter_by(ActiveFilters(query="sunset")) == []
    assert filter_by(ActiveFilters(query="sunest")) != []
    assert filter_by(ActiveFilters(query="albmus")) == []
