"""When a match has the title of the user's file, and when it has another."""

from __future__ import annotations

from dataclasses import replace

import pytest

from artwall.artworks.record import ArtworkRecord, Place
from artwall.curator.curating.matching.titles import has_same_title, same_title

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


@pytest.mark.parametrize(
    ("own", "title"),
    [
        # Only the kind of work is the same.
        ("Retrato de una mujer", "Retrato de un hombre"),
        ("Ritratto di donna", "Ritratto di uomo"),
        ("Stilleven met vis en fruit", "Stilleven met bloemen"),
        # The file has a title of a kind with one more word, which fits many works.
        ("Paysage avec un pont à Arles en hiver", "Paysage d’hiver"),
        (
            "Naturaleza muerta con frutas y botella roja MoMA",
            "Naturaleza muerta con frutas",
        ),
        ("Natura morta con frutta e bottiglia rossa MoMA", "Natura morta con frutta"),
        # They share small words.
        ("La casa de las flores", "La niña de las trenzas"),
        ("Il ponte sul fiume", "Il gatto sul tetto"),
        # They have no title.
        ("Ohne Titel", "Ohne Titel"),
        ("Sin título (rojo)", "Sin título (azul)"),
    ],
)
def test_a_kind_of_work_and_small_words_are_no_title(own: str, title: str) -> None:
    assert not same(own, title, "Somebody Else")


@pytest.mark.parametrize(
    ("own", "title"),
    [
        ("Matisse The Red Studio MoMA New York 1911", "The Red Studio"),
        ("Zurbarán Agnus Dei Prado Madrid", "Agnus Dei"),
        ("Gilbert All is Vanity framed print", "All is Vanity"),
        ("The Sin", "The Sin"),
        ("Dorothea Lange The Open Door", "The Open Door"),
        ("Gainsborough Nell Gwyn portrait large file", "Portrait of Nell Gwyn"),
        ("El baño del caballo Sorolla", "El baño del caballo"),
    ],
)
def test_a_word_that_is_small_in_another_language_still_counts(
    own: str, title: str
) -> None:
    assert same(own, title, "Somebody Else")


@pytest.mark.parametrize(
    "version",
    [
        *("Study for The Jewish Bride", "Copy of The Jewish Bride"),
        *("Studie voor The Jewish Bride", "Schets voor The Jewish Bride"),
        *("Skizze zu The Jewish Bride", "Fassung von The Jewish Bride"),
        *("Esquisse pour The Jewish Bride", "Copie de The Jewish Bride"),
        *("Boceto para The Jewish Bride", "Estudio para The Jewish Bride"),
        *("Bozzetto per The Jewish Bride", "Studio per The Jewish Bride"),
    ],
)
def test_a_study_a_sketch_and_a_copy_are_other_works(version: str) -> None:
    assert not same_title([version], ["The Jewish Bride"], "Rembrandt")
    assert same_title([version], [version.lower()], "Rembrandt")


def test_a_studio_in_a_title_is_no_study() -> None:
    title = "The Studio of the Painter with a Model"
    assert same_title([title], ["The Painter with a Model in the Studio"], "Corot")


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
