"""Which title of a work Artwall searches for itself, without the artist."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.by_artist import ARTIST
from support.client import rescan
from support.copies import copy_to
from support.curating import details, edit
from support.curator_runs import artwork_id
from support.fake_wikidata import Wikidata
from support.files import make_image
from support.scripted_model import Script
from support.title_search import answers_to


def named(client: TestClient, art_root: Path, file: str) -> str:
    """Hang a work with this file name, and return its ID."""
    make_image(art_root / "Seascapes" / file, (9, 99, 9))
    rescan(client)
    return artwork_id(client, file)


@pytest.mark.parametrize(
    ("file", "title"),
    [
        ("Alfred Sisley - The Flood (1876).jpg", "The Flood"),
        ("The Flood.jpg", "The Flood"),
        ("the_flood_1876.jpg", "the flood 1876"),
        ("春.jpg", "春"),
        ("IMG_0002.jpg", None),
        ("DSC01234.jpg", None),
        ("Photo 12.jpg", None),
        ("1876.jpg", None),
        ("Alfred Sisley - 1876.jpg", None),
    ],
)
def test_the_title_comes_from_the_name_of_the_file_when_that_tells_one(
    client: TestClient,
    scripts: list[Script],
    art_root: Path,
    file: str,
    title: str | None,
) -> None:
    [answer] = answers_to(
        client, scripts, named(client, art_root, file), "Sisley painting"
    )

    assert answer.get("title_search", {}).get("words") == title


@pytest.mark.parametrize(
    ("title", "searched"),
    [
        ("Sisley, Alfred: The Flood", "The Flood"),
        ("The Flood by Alfred Sisley", "The Flood"),
        ("SISLEY The Flood", "The Flood"),
        ("Alfred the Great", "Alfred the Great"),
        ("Alfred Sisley", None),
    ],
)
def test_the_name_of_a_known_artist_is_left_out_of_the_title(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    title: str,
    searched: str | None,
) -> None:
    edit(client, winter, {"title": title, "artist": ARTIST})

    [answer] = answers_to(client, scripts, winter, "painting")

    assert answer.get("title_search", {}).get("words") == searched


def test_a_title_that_the_curator_may_not_know_is_not_searched(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    art_root: Path,
    wikidata: Wikidata,
) -> None:
    """The title of a new work comes from its first file, here outside the art."""
    make_image(art_root / "Downloads" / "Secret Garden.jpg", (7, 77, 7))
    copy_to(art_root, "Downloads/Secret Garden.jpg", "Seascapes/Quiet River.jpg")
    rescan(client)
    hidden = artwork_id(client, "Secret Garden.jpg")
    assert details(client, hidden)["title"] == "Secret Garden"

    [answer] = answers_to(client, scripts, hidden, "Sisley Winter")

    assert answer["title_search"]["words"] == "Quiet River"
    assert "Secret" not in str(wikidata.requests)


@pytest.mark.parametrize(
    ("file", "artist_is_known"),
    [
        ("Alfred Sisley - The Flood.jpg", True),
        ("alfred_sisley_the_flood.jpg", False),
    ],
)
def test_it_hears_when_the_title_can_still_have_the_artist(
    client: TestClient,
    scripts: list[Script],
    art_root: Path,
    file: str,
    artist_is_known: bool,
) -> None:
    [answer] = answers_to(client, scripts, named(client, art_root, file), "Sisley snow")

    why = answer["title_search"]["why"]
    assert ("without the artist, which finds" in why) is artist_is_known
    assert ("does not know the artist" in why) is not artist_is_known
