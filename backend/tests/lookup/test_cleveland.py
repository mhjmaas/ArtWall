"""Searching the Cleveland Museum of Art, and what it calls the artists of a work."""

from __future__ import annotations

import pytest

from artwall.lookup.cleveland import with_plain_artists
from artwall.lookup.search import read_result
from support.fake_museums import CLEVELAND

WATER_LILIES = {
    "id": 136510,
    "title": "Water Lilies (Agapanthus)",
    "creation_date_earliest": 1915,
    "description": "A skilled horticulturalist as well as an artist.",
    "url": "https://clevelandart.org/art/1960.81",
    "images": {
        "annotation": None,
        "web": {"url": "https://openaccess-cdn.clevelandart.org/1960.81_web.jpg"},
    },
    "creators": [
        {"description": "Claude Monet (French, 1840–1926)", "qualifier": None},
        {"description": "Someone Else (French)", "qualifier": None},
    ],
}
"""As the museum answered on 2026-12-22, with less about the artist."""


def test_a_work_is_read_with_only_the_name_of_its_artist() -> None:
    found = read_result(CLEVELAND, WATER_LILIES)
    assert (found.title, found.artist, found.year) == (
        "Water Lilies (Agapanthus)",
        "Claude Monet",
        1915,
    )
    assert found.description == "A skilled horticulturalist as well as an artist."
    assert found.picture == "https://openaccess-cdn.clevelandart.org/1960.81_web.jpg"
    assert found.link == "https://clevelandart.org/art/1960.81"


def test_a_work_without_an_artist_and_a_picture_is_read_too() -> None:
    found = read_result(CLEVELAND, {"title": "Vase", "creators": [], "images": None})
    assert (found.title, found.artist, found.picture) == ("Vase", None, None)


@pytest.mark.parametrize(
    ("written", "qualifier", "name"),
    [
        ("Coëtivy Master (French)", None, "Coëtivy Master"),
        ("Gakutei Harunobu (Japanese, 1786(?)–1868)", None, "Gakutei Harunobu"),
        ("Sem (Georges Gourçat) (French, 1863–1934)", None, "Sem (Georges Gourçat)"),
        ("Arthur (Art) Smith, (American, 1917–1982)", None, "Arthur (Art) Smith"),
        ("Hyperion Press", None, "Hyperion Press"),
        ("(French)", None, "(French)"),
        ("Broken) name)", None, "Broken) name)"),
        ("Lucas van Leyden (1494–1533)", "copy after", "Copy after Lucas van Leyden"),
        ("Giulio Campi (Italian)", "attributed to", "Attributed to Giulio Campi"),
        ("Rembrandt (Dutch)", "followers of", "Followers of Rembrandt"),
        ("Rodin (French)", "cast by", "Cast by Rodin"),
        ("Rodin (French)", "assistant of", "Assistant of Rodin"),
        ("René Lalique (French)", "firm of", "René Lalique"),
        ("James Ives (American)", "and", "James Ives"),
    ],
)
def test_artists_are_names(written: str, qualifier: str | None, name: str) -> None:
    work = {"creators": [{"description": written, "qualifier": qualifier}]}
    assert with_plain_artists(work) == {
        "creators": [{"description": name, "qualifier": qualifier}]
    }


@pytest.mark.parametrize(
    "work", [None, "x", {}, {"creators": None}, {"creators": [None, 1, {"a": 1}]}]
)
def test_what_is_not_as_expected_stays_as_it_is(work: object) -> None:
    assert with_plain_artists(work) == work
