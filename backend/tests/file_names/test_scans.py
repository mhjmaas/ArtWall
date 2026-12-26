"""What a scan takes from the names of files."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory, rescan, wait_for_art, wait_for_initial_scan
from support.file_name_requests import (
    file_names,
    hang_named,
    hang_paintings,
    named,
    switch,
)
from support.files import hang_pictures


@pytest.mark.parametrize(
    ("name", "title", "artist", "year"),
    [
        (
            "Eugène Boudin - Montagnes, Environs de Nice (1892).jpg",
            "Montagnes, Environs de Nice",
            "Eugène Boudin",
            1892,
        ),
        ("Gustav Klimt - Fulfillment.jpg", "Fulfillment", "Gustav Klimt", None),
        # The last name first, as in a catalog.
        (
            "Bellows, George - A Fresh Breeze.jpg",
            "A Fresh Breeze",
            "George Bellows",
            None,
        ),
        ("Vos, Cornelis de - A Child.jpg", "A Child", "Cornelis de Vos", None),
        # Only a dash between spaces divides, and only the first one.
        (
            "Camille Pissarro -  Landscape, Ile-de-France.jpg",
            "Landscape, Ile-de-France",
            "Camille Pissarro",
            None,
        ),
        (
            "Henri de Toulouse-Lautrec – Jane Avril - Study.jpg",
            "Jane Avril - Study",
            "Henri de Toulouse-Lautrec",
            None,
        ),
        # An ending that was added twice.
        (
            "Georges Valmier -  Composition (1921).jpg.jpg",
            "Composition",
            "Georges Valmier",
            1921,
        ),
        # As Wikimedia Commons names its downloads.
        ("Gustav_Klimt_-_The_Kiss.jpg", "The Kiss", "Gustav Klimt", None),
        # The number that Artwall gives a name that was taken.
        ("Gustav Klimt - The Kiss (1908) (2).jpg", "The Kiss", "Gustav Klimt", 1908),
        # Numbers that are no year stay in the title.
        ("Paul Klee - Garden (2).jpg", "Garden (2)", "Paul Klee", None),
        ("Paul Klee - Garden (1920) (1922).jpg", "Garden (1920)", "Paul Klee", 1922),
        ("Paul Klee - Garden (9999) (2).jpg", "Garden (9999) (2)", "Paul Klee", None),
        ("Paul Klee - Garden (1920-1922).jpg", "Garden (1920-1922)", "Paul Klee", None),
        ("Paul Klee - Garden (9999).jpg", "Garden (9999)", "Paul Klee", None),
    ],
)
def test_the_first_scan_reads_names_when_many_pictures_are_named_so(
    art_root: Path,
    client_factory: ClientFactory,
    name: str,
    title: str,
    artist: str,
    year: int | None,
) -> None:
    hang_paintings(art_root)
    hang_named(art_root, name)

    with client_factory() as client:
        assert named(client, name) == (title, artist, year)


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("Garden in Spring.jpg", "Garden in Spring"),
        ("Harbor (2).jpg", "Harbor (2)"),
        ("Marc-Franz-The-Tiger.jpg", "Marc Franz The Tiger"),
        ("01 - Sunrise.jpg", "01 Sunrise"),
        ("2019-08-12 - Beach.jpg", "2019 08 12 Beach"),
        ("Paul Klee - (1920).jpg", "Paul Klee (1920)"),
        (" - Sunrise.jpg", "Sunrise"),
        (
            "A vase with flowers on a small table - Paul Klee.jpg",
            "A vase with flowers on a small table Paul Klee",
        ),
    ],
)
def test_a_name_that_starts_with_no_artist_is_the_title(
    art_root: Path, client_factory: ClientFactory, name: str, title: str
) -> None:
    hang_paintings(art_root)
    hang_named(art_root, name)

    with client_factory() as client:
        assert named(client, name) == (title, None, None)


KISS = "Gustav Klimt - The Kiss (1908).jpg"


def describe(picture: Path, **fields: object) -> None:
    """Describe a picture in its sidecar."""
    picture.with_suffix(".json").write_text(json.dumps(fields), encoding="utf-8")


def embed(picture: Path, title: str | None, artist: str | None, date: str) -> None:
    """Put details in a picture itself, as cameras and scanners do."""
    exif = Image.Exif()
    for tag, value in ((270, title), (315, artist), (306, date)):
        if value is not None:
            exif[tag] = value
    with Image.open(picture) as image:
        image.save(picture, exif=exif)


def test_a_sidecar_wins_and_the_name_fills_in_what_it_lacks(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root)
    hang_named(art_root, KISS)
    describe(art_root / "Named" / KISS, title="Lovers", year=1907)

    with client_factory() as client:
        assert named(client, KISS) == ("Lovers", "Gustav Klimt", 1907)


def test_details_in_the_picture_win_but_for_the_year(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """The date in a picture is often when it was scanned or edited."""
    hang_paintings(art_root)
    hang_named(art_root, KISS)
    embed(art_root / "Named" / KISS, "Lovers", "Klimt", "2019:08:12 10:00:00")

    with client_factory() as client:
        assert named(client, KISS) == ("Lovers", "Klimt", 1908)


def test_the_date_in_the_picture_stays_when_the_name_has_no_year(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root)
    name = "Gustav Klimt - The Kiss.jpg"
    hang_named(art_root, name)
    embed(art_root / "Named" / name, None, None, "2019:08:12 10:00:00")

    with client_factory() as client:
        assert named(client, name) == ("The Kiss", "Gustav Klimt", 2019)


def test_with_few_named_pictures_every_name_is_a_title(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root, 19)

    with client_factory() as client:
        title = "Paul Klee Garden 000 (1901)"
        assert named(client, "Paul Klee - Garden 000 (1901).png") == (title, None, None)


def test_a_few_named_pictures_among_many_others_are_chance(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root, 20)
    # With the three in Albums, 201 in all.
    hang_pictures(art_root, 178)

    with client_factory() as client:
        assert file_names(client)["read"] is False


def test_a_tenth_of_all_pictures_is_no_chance(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root, 20)
    hang_pictures(art_root, 177)

    with client_factory() as client:
        assert file_names(client)["read"] is True


def test_only_the_first_scan_decides(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Titles do not change by themselves once the art hangs."""
    hang_paintings(art_root, 19)

    with client_factory() as client:
        hang_named(art_root, KISS)
        rescan(client)

        assert file_names(client)["read"] is False
        assert file_names(client)["named"] == 20
        assert named(client, KISS)[1] is None


def test_an_empty_art_folder_decides_nothing(
    settings: Settings, tmp_path: Path
) -> None:
    empty = tmp_path / "later"
    empty.mkdir()
    with TestClient(create_app(replace(settings, art_root=empty))) as client:
        wait_for_initial_scan(client)
        hang_paintings(empty)
        rescan(client)

        assert file_names(client)["read"] is True


def before_names_were_read(data_dir: Path) -> None:
    """Leave undecided whether names are read, as an update of Artwall 0.2.0 does."""
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.execute("DELETE FROM file_names")
        connection.commit()


def test_the_first_scan_after_an_update_fills_in_the_art_that_is_there(
    settings: Settings, art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root, 19)
    garden = "Paul Klee - Garden 000 (1901).png"
    with client_factory() as client:
        assert named(client, garden)[1] is None
    before_names_were_read(settings.data_dir)
    hang_named(art_root, KISS)

    with client_factory() as client:
        assert named(client, garden) == ("Garden 000", "Paul Klee", 1901)
        assert named(client, KISS) == ("The Kiss", "Gustav Klimt", 1908)


def test_starting_over_looks_at_the_names_again(
    art_root: Path, client_factory: ClientFactory
) -> None:
    hang_paintings(art_root)

    with client_factory() as client:
        switch(client, on=False)
        assert client.post("/api/start-over", json={"settings_too": False}).is_success
        wait_for_art(client, lambda page: page["total"] == 23)

        assert file_names(client)["read"] is True
