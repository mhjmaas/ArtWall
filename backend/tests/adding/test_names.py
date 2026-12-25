"""The name that a picture gets in a folder."""

from __future__ import annotations

import unicodedata

import pytest
from fastapi.testclient import TestClient

from artwall.adding.names import cleaned_name, name_of_work
from artwall.art_root.file_names import read_file_name
from artwall.core.config import Settings
from support.files import make_image
from support.pictures_to_add import name_for, picture, saved, sent


@pytest.mark.parametrize(
    ("name", "becomes"),
    [
        ("Harbor.jpg", "Harbor.jpg"),
        # A right ending stays as it is.
        ("Harbor.JPG", "Harbor.JPG"),
        ("Harbor.jpeg", "Harbor.jpeg"),
        ("Harbor.png", "Harbor.jpg"),
        ("Harbor.heic", "Harbor.jpg"),
        ("Harbor", "Harbor.jpg"),
        ("St. Remy", "St. Remy.jpg"),
        ("Nocturne: Blue.jpg", "Nocturne - Blue.jpg"),
        ("Nocturne:Blue.jpg", "Nocturne-Blue.jpg"),
        ("Sun/Moon\\Star|Sky.jpg", "Sun-Moon-Star-Sky.jpg"),
        ('Who *Is* "It" <now>?.jpg', "Who Is It now.jpg"),
        ("Har\x00bor\x1f\x7f.jpg", "Harbor.jpg"),
        ("Two   spaces .jpg", "Two spaces.jpg"),
        ("...And After. .jpg", "And After.jpg"),
        ("CON.jpg", "_CON.jpg"),
        ("lpt1.jpg", "_lpt1.jpg"),
        ("nul.old.jpg", "_nul.old.jpg"),
        ("Contour.jpg", "Contour.jpg"),
        ("???.jpg", "Picture.jpg"),
        (".jpg", "Picture.jpg"),
        ("", "Picture.jpg"),
        ("../../etc/passwd", "-..-etc-passwd.jpg"),
        ("Café.jpg", "Café.jpg"),
    ],
)
def test_a_name_is_cleaned(name: str, becomes: str) -> None:
    assert cleaned_name(name, "JPEG").numbered(1) == becomes


@pytest.mark.parametrize("number", [1, 2, 10])
@pytest.mark.parametrize("letter", ["a", "é", "界", "🌊", "👩🏽‍🎨", "g̈"])
def test_a_long_name_is_cut_between_letters(letter: str, number: int) -> None:
    whole = cleaned_name(letter * 300 + ".jpeg", "JPEG").numbered(number)
    end = ".jpeg" if number == 1 else f" ({number}).jpeg"
    assert whole.endswith(end)
    assert 255 - len(letter.encode()) < len(whole.encode()) <= 255
    assert whole.removesuffix(end).replace(letter, "") == ""


@pytest.mark.parametrize(
    ("title", "in_name"),
    [
        ("Nocturne: Blue", "Nocturne - Blue"),
        ("Sun/Moon", "Sun-Moon"),
        ("Who Is It?", "Who Is It"),
        ("...And After", "And After"),
        ("And After...", "And After"),
        ("CON", "CON"),
    ],
)
def test_a_work_gives_its_file_a_name(title: str, in_name: str) -> None:
    named = name_of_work("..Anna Vos.", title, 1931, "IMG_1.JPG", "JPEG")
    assert named.numbered(1) == f"Anna Vos - {in_name} (1931).JPG"
    named = name_of_work("Anna Vos", title, None, "IMG_1.png", "JPEG")
    assert named.numbered(2) == f"Anna Vos - {in_name} (2).jpg"


@pytest.mark.parametrize(
    ("artist", "title", "year"),
    [
        ("Anna Vos", "Hill", 31),
        ("Anna Vos", "Hill", 1931),
        ("Gustav Klimt", "The Kiss", 1908),
    ],
)
@pytest.mark.parametrize("number", [1, 2])
def test_the_reader_of_file_names_reads_a_name_back(
    artist: str, title: str, year: int, number: int
) -> None:
    named = name_of_work(artist, title, year, "a.jpg", "JPEG").numbered(number)
    told = read_file_name(named)
    assert told is not None
    assert (told.artist, told.title, told.year) == (artist, title, year)


def test_a_name_that_windows_reserves_is_avoided_in_an_artist_too() -> None:
    named = name_of_work("Con. Smith", "Hill", 1931, "a.jpg", "JPEG")
    assert named.numbered(1) == "_Con. Smith - Hill (1931).jpg"


@pytest.mark.parametrize(
    ("artist", "title"),
    [(None, "Dusk"), ("Anna Vos", None), ("Anna Vos", "???"), ("...", "Dusk")],
)
def test_without_an_artist_or_a_title_the_file_keeps_its_name(
    artist: str | None, title: str | None
) -> None:
    named = name_of_work(artist, title, 1931, "IMG: 1.jpg", "JPEG")
    assert named.numbered(1) == "IMG - 1.jpg"


@pytest.mark.parametrize("letter", ["a", "é", "界", "🌊", "g̈"])
def test_a_long_title_is_cut_and_the_year_stays(letter: str) -> None:
    named = name_of_work("Anna Vos", letter * 400, 1931, "IMG_1.jpeg", "JPEG")
    whole = named.numbered(2)
    end = " (1931) (2).jpeg"
    assert whole.endswith(end)
    assert 255 - len(letter.encode()) < len(whole.encode()) <= 255
    title = whole.removeprefix("Anna Vos - ").removesuffix(end)
    assert title and title.replace(letter, "") == ""


def test_an_endless_artist_leaves_room_for_the_title() -> None:
    whole = name_of_work("界" * 200, "Dusk", 1931, "a.jpg", "JPEG").numbered(1)
    assert whole.endswith("界 - Dusk (1931).jpg")
    assert len(whole.encode()) <= 255


def test_the_server_tells_the_name_before_saving(
    client: TestClient, settings: Settings
) -> None:
    id = sent(client, picture(), "Harbor: Night.png")["id"]
    assert name_for(client, id) == {"name": "Harbor - Night.jpg", "numbered": False}
    (settings.art_root / "Albums" / "harbor - night.json").write_text("{}")
    assert name_for(client, id) == {"name": "Harbor - Night (2).jpg", "numbered": True}
    assert name_for(client, id, "")["numbered"] is False
    assert name_for(client, id, None)["name"] == "Harbor - Night.jpg"
    assert saved(client, id)["artwork"]["filename"] == "Harbor - Night (2).jpg"


@pytest.mark.parametrize(
    "there", ["HARBOR.jpg", "harbor.png", "Harbor.json", "Harbor.txt", "Harbor"]
)
def test_a_name_is_taken_by_any_file_that_is_called_like_it(
    client: TestClient, settings: Settings, there: str
) -> None:
    (settings.art_root / "Albums" / there).write_text("{}")
    id = sent(client, picture())["id"]
    assert name_for(client, id)["name"] == "Harbor (2).jpg"
    (settings.art_root / "Albums" / "harbor (2).tif").write_text("")
    assert name_for(client, id)["name"] == "Harbor (3).jpg"


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_accents_are_the_same_in_both_of_their_forms(
    client: TestClient, settings: Settings, form: str
) -> None:
    there = unicodedata.normalize(form, "Café.png")
    make_image(settings.art_root / "Albums" / there, (1, 2, 3))
    other = "NFD" if form == "NFC" else "NFC"
    id = sent(client, picture(), unicodedata.normalize(other, "Café.jpg"))["id"]
    assert saved(client, id)["artwork"]["filename"] == "Café (2).jpg"


def test_a_name_that_the_catalog_still_has_is_taken(
    client: TestClient, settings: Settings
) -> None:
    """The file was just deleted, and no scan noticed."""
    client.app.state.scan_manager.note_change = lambda path: None  # type: ignore[attr-defined]
    (settings.art_root / "Albums" / "Dawn.jpg").unlink()
    id = sent(client, picture(), "Dawn.jpg")["id"]
    assert saved(client, id)["artwork"]["filename"] == "Dawn (2).jpg"
