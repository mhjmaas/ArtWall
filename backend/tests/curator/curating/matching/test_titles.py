"""When a match has the title of the user's file, and when it has another."""

from __future__ import annotations

from dataclasses import replace

import pytest

from artwall.artworks.record import ArtworkRecord, Place
from artwall.curator.curating.matching.titles import has_same_title

RECORD = ArtworkRecord(
    id="work",
    sha256="0",
    relative_path="",
    title="",
    artist=None,
    year=None,
    width=None,
    height=None,
    orientation=None,
    format=None,
    file_size=1,
    modified_at=0,
)


def same(own: str, title: str, artist: str, *others: str) -> bool:
    path = f"Art/{own}.jpg"
    record = replace(
        RECORD, relative_path=path, title=own, places=(Place(path, 1, 0, mark="art"),)
    )
    return has_same_title(record, [title, *others], artist)


@pytest.mark.parametrize(
    ("own", "title", "artist"),
    [
        ("Paul Signac - La Rochelle", "La Rochelle", "Paul Signac"),
        ("PAUL CEZANNE les joueurs de carte", "Les Joueurs de Cartes", "Paul Cézanne"),
        ("the-yellow-cow-1911(1)", "The Yellow Cow", "Franz Marc"),
        ("Kandinsky Composition 7", "Composition 7", "Wassily Kandinsky"),
        ("Kandinsky Composition VII", "Composition VII", "Wassily Kandinsky"),
        ("Sisley - Landscape", "Landscape", "Alfred Sisley"),
        # Files often have more words than the title.
        (
            "Van Gogh Starry Night MoMA New York Google Art Project",
            "The Starry Night",
            "Vincent van Gogh",
        ),
    ],
)
def test_the_same_title(own: str, title: str, artist: str) -> None:
    assert same(own, title, artist)


@pytest.mark.parametrize(
    ("own", "title", "artist"),
    [
        ("Alfred Sisley - Winter Landscape", "Snow at Louveciennes", "Alfred Sisley"),
        # They share the artist, a small word, a number, or one word of two.
        ("Alfred Sisley - The Flood", "The Bridge", "Alfred Sisley"),
        ("IMG_1878", "1878", "Alfred Sisley"),
        ("Alfred Sisley", "Snow at Louveciennes", "Alfred Sisley"),
        ("Winter at Louveciennes", "Snow at Louveciennes", "Alfred Sisley"),
        # One of them is only a part of the other, which fits many works.
        ("Winter Landscape", "Landscape", "Alfred Sisley"),
        ("Self-Portrait 1887", "Self-Portrait with Bandaged Ear", "Vincent van Gogh"),
        ("Self-Portrait with Bandaged Ear", "Self-Portrait", "Vincent van Gogh"),
        ("Paul Signac - La Rochelle", "Port of La Rochelle", "Paul Signac"),
        # Works in a series differ only by their number.
        ("Composition 7", "Composition 8", "Wassily Kandinsky"),
        ("Composition VII", "Composition VIII", "Wassily Kandinsky"),
        ("Composition", "Composition 8", "Wassily Kandinsky"),
    ],
)
def test_another_title(own: str, title: str, artist: str) -> None:
    assert not same(own, title, artist)


def test_a_title_in_another_language_counts() -> None:
    assert same("Die Welle Hagemeister", "The Wave", "Karl Hagemeister", "Die Welle")
    assert not same("Winter Landscape", "The Flood", "Alfred Sisley", "Landschaft")


def test_the_name_of_any_copy_counts() -> None:
    record = replace(
        RECORD,
        relative_path="A/IMG_1.jpg",
        title="Mine",
        places=(
            Place("A/IMG_1.jpg", 1, 0, mark="art"),
            Place("B/Snow at Louveciennes.jpg", 1, 0, mark="art"),
        ),
    )

    assert has_same_title(record, ["Snow at Louveciennes"], "Alfred Sisley")
