"""What Artwall searches for by itself: the artist and the title of a work, from its
details or the name of its file, without what no source has."""

from __future__ import annotations

from dataclasses import replace

import pytest

from artwall.art_root.file_names import title_fallback, with_named_details
from artwall.artworks.origins import USER, Origins
from artwall.artworks.record import Place
from artwall.curator.curating.search_words import artist_of, searches_for
from support.queue_runs import record

SISLEY = "Alfred Sisley"


def of_file(name: str, *, read: bool = False) -> list[str]:
    """Return the searches for a new work in a file with this name, when names are read
    or not."""
    path = f"Art/{name}.jpg"
    work = replace(
        record(path),
        title=title_fallback(path),
        title_from_name=True,
        places=(Place(path, 1, 0),),
    )
    return searches_for(with_named_details(work, [path]) if read else work)


def of_details(title: str, artist: str | None) -> list[str]:
    """Return the searches for a work with details that somebody filled in."""
    work = replace(
        record("Art/IMG_1.jpg"),
        title=title,
        artist=artist,
        origins=Origins(fields={"title": USER, "artist": USER}),
    )
    return searches_for(work)


@pytest.mark.parametrize("read", [True, False], ids=["names are read", "or not"])
@pytest.mark.parametrize(
    ("name", "searches"),
    [
        ("Alfred Sisley - The Flood (1876)", [f"{SISLEY} The Flood", "The Flood"]),
        ("Sisley, Alfred - The Flood", [f"{SISLEY} The Flood", "The Flood"]),
        ("The Flood", ["The Flood"]),
        ("the_flood_1876", ["the flood 1876"]),
        ("春", ["春"]),
        ("IMG_0002", []),
        ("DSC01234", []),
        ("Photo 12", []),
        ("1876", []),
        ("Alfred Sisley - 1876", []),
        ("Unknown - The Flood", ["The Flood"]),
        ("Onbekende kunstenaar - The Flood", ["The Flood"]),
        ("Zonder titel", []),
        ("Sin título 3 - Kopie", []),
        ("Sin", ["Sin"]),
        # The names of real files.
        (
            "John Constable - Cloud Study (2)",
            ["John Constable Cloud Study", "Cloud Study"],
        ),
        ("Claude Monet - Argenteuil(2)", ["Claude Monet Argenteuil", "Argenteuil"]),
        (
            "Paul Klee - May Picture (3) (1925)",
            ["Paul Klee May Picture", "May Picture"],
        ),
        (
            "Gustav Klimt - Apple Tree by Klimt",
            ["Gustav Klimt Apple Tree", "Apple Tree"],
        ),
        (
            "Henri Edmond Cross - Venice-The Giudecca",
            ["Henri Edmond Cross Venice The Giudecca", "Venice The Giudecca"],
        ),
        (
            "Leonardo da Vinci - Leonardo da Vinci_s The Last Supper",
            ["Leonardo da Vinci The Last Supper", "The Last Supper"],
        ),
        ("Franz Marc - Marc-Franz-The-Tiger", ["Franz Marc The Tiger", "The Tiger"]),
        (
            "Henri Matisse - Red room CR",
            ["Henri Matisse Red room CR", "Red room CR", "Red room"],
        ),
        (
            "Paul Cézanne - Paul Cézanne - The Basket of Apples",
            ["Paul Cézanne The Basket of Apples", "The Basket of Apples"],
        ),
        ("Piet Mondrian_s Broadway Boogie", ["Piet Mondrian Broadway Boogie"]),
        (
            "Claude Monet - Madame Monet and Her Son",
            ["Claude Monet Madame Monet and Her Son", "Madame Monet and Her Son"],
        ),
        (
            "Henri Matisse - Design for cover of Matisse His Art and His Public",
            [
                "Henri Matisse Design for cover of Matisse His Art and His Public",
                "Design for cover of Matisse His Art and His Public",
            ],
        ),
    ],
)
def test_the_words_come_from_the_name_of_the_file(
    name: str, searches: list[str], read: bool
) -> None:
    assert of_file(name, read=read) == searches


@pytest.mark.parametrize(
    ("title", "alone"),
    [
        ("Sisley, Alfred: The Flood", "The Flood"),
        ("The Flood by Alfred Sisley", "The Flood"),
        ("SISLEY The Flood", "The Flood"),
        ("Sisley's Flood", "Flood"),
        ("Alfred the Great", "Alfred the Great"),
        ("The Flood - Alfred Sisley", "The Flood"),
        ("Alfred Sisley - Sisley - The Flood", "The Flood"),
        ("The Flood by Sisley (detail)", "The Flood (detail)"),
        ("Madame Sisley at Home", "Madame Sisley at Home"),
    ],
)
def test_the_name_of_a_known_artist_is_left_out_of_the_title(
    title: str, alone: str
) -> None:
    assert of_details(title, SISLEY)[:2] == [f"{SISLEY} {alone}", alone]


def test_a_title_that_is_only_the_artist_is_none() -> None:
    assert of_details(SISLEY, SISLEY) == []


@pytest.mark.parametrize(
    ("title", "shorter"),
    [
        ("Scarlet Ibis from Birds of America", "Scarlet Ibis"),
        ("Scarlet Ibis (Plate 397)", "Scarlet Ibis"),
        ("Scarlet Ibis [detail]", "Scarlet Ibis"),
        ("Scarlet Ibis, 1837", "Scarlet Ibis"),
        ("Scarlet Ibis - Havell edition", "Scarlet Ibis"),
        ("Scarlet Ibis — Havell edition", "Scarlet Ibis"),
        ("Scarlet Ibis, Plate 397, from Birds of America", "Scarlet Ibis"),
        # What is left of the first tells too little, so only the last goes.
        ("View, Tahiti from the Sea", "View, Tahiti"),
        ("From the Lake, No. 1", "From the Lake"),
        ("View from the Window", None),
        ("Composition, 1921", None),
        ("Still Life (Apples)", None),
        ("397, Scarlet Ibis", None),
        ("No. 5 (Red)", None),
        ("Untitled from a Series", None),
        ("Self-Portrait", None),
        ("Blue-Green Harbour", None),
        ("Vue de la mer", None),
        ("Water Serpents II", None),
        ("Scarlet Ibis", None),
    ],
)
def test_the_last_search_is_without_an_ending_that_a_source_can_lack(
    title: str, shorter: str | None
) -> None:
    whole = ["John James Audubon " + title, title]

    searches = of_details(title, "John James Audubon")

    assert searches == [*whole, *([shorter] if shorter else [])]


def test_the_same_words_are_not_searched_twice() -> None:
    assert of_details("The Flood", None) == ["The Flood"]


def test_long_words_are_shortened() -> None:
    [first, *_] = of_details("Snow at Louveciennes " * 20, SISLEY)

    assert first.startswith(f"{SISLEY} Snow at Louveciennes")
    assert len(first) <= 200


def test_an_artist_that_the_user_cleared_is_not_read_from_the_file_again() -> None:
    path = f"Art/{SISLEY} - The Flood.jpg"
    work = replace(record(path), title="The Flood", places=(Place(path, 1, 0),))
    assert artist_of(work) == SISLEY

    cleared = replace(work, origins=Origins(fields={"artist": USER}))

    assert artist_of(cleared) is None
    assert searches_for(cleared) == ["The Flood"]
