"""Receiving a picture to add, what is told about it, and its preview."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageCms

from artwall.core.config import Settings
from support.files import file_snapshot
from support.pictures_to_add import (
    in_quarters,
    picture,
    preview,
    sent,
    waiting_files,
)


def test_a_picture_waits_outside_the_art_root(
    client: TestClient, settings: Settings
) -> None:
    before = file_snapshot(settings.art_root)
    content = picture()
    told = sent(client, content, "Concatenation (1962) – é.jpg")
    assert len(told.pop("id")) >= 32
    assert told == {
        "name": "Concatenation (1962) – é.jpg",
        "format": "JPEG",
        "width": 320,
        "height": 200,
        "moves": False,
        "turned": False,
        "has_date": False,
        "has_place": False,
        "needs_preview": False,
        "details": {"title": None, "artist": None, "year": None, "tags": []},
        "known": None,
    }
    # Byte for byte.
    assert content in [path.read_bytes() for path in waiting_files(settings)]
    assert file_snapshot(settings.art_root) == before


@pytest.mark.parametrize("format", ["BMP", "GIF", "JPEG", "PNG", "TIFF", "WEBP"])
@pytest.mark.parametrize("name", ["Harbor.png", "Harbor.jpg", "Harbor"])
def test_the_content_tells_the_format(
    client: TestClient, format: str, name: str
) -> None:
    told = sent(client, picture(format), name)
    assert (told["format"], told["width"], told["height"]) == (format, 320, 200)
    assert preview(client, told["id"]).size == (320, 200)


@pytest.mark.parametrize("format", ["JPEG", "PNG", "TIFF", "WEBP"])
@pytest.mark.parametrize("orientation", range(1, 9))
def test_a_picture_stands_upright(
    client: TestClient, format: str, orientation: int
) -> None:
    told = sent(client, in_quarters(orientation, format))
    assert (told["width"], told["height"]) == (60, 40)
    assert told["turned"] is (orientation > 1)
    seen = preview(client, told["id"]).convert("RGB")
    assert seen.size == (60, 40)
    corners = [(8, 8), (52, 8), (8, 32), (52, 32)]
    colors = [
        tuple(value > 100 for value in seen.getpixel(corner)) for corner in corners
    ]
    assert colors == [
        (True, False, False),
        (False, True, False),
        (False, False, True),
        (True, True, True),
    ]


@pytest.mark.parametrize(
    ("orientation", "size"),
    [(1, (60, 40)), (3, (60, 40)), (6, (40, 60)), (8, (40, 60))],
)
def test_a_tiff_with_its_mark_only_in_xmp_is_told_as_it_is_seen(
    client: TestClient, orientation: int, size: tuple[int, int]
) -> None:
    """Pillow turns a TIFF by itself, but not for this mark."""
    xmp = f'''<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF
        xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description
        xmlns:tiff="http://ns.adobe.com/tiff/1.0/" tiff:Orientation="{orientation}"/>
        </rdf:RDF></x:xmpmeta>'''
    content = BytesIO()
    Image.new("RGB", (60, 40)).save(content, "TIFF", tiffinfo={700: xmp.encode()})
    told = sent(client, content.getvalue(), "Scan.tif")
    assert (told["width"], told["height"]) == size
    assert preview(client, told["id"]).size == size


def test_a_preview_of_16_bits_keeps_its_grays(client: TestClient) -> None:
    row = b"".join(gray.to_bytes(2, "little") * 30 for gray in (5000, 32768, 60000))
    grays = Image.frombytes("I;16", (90, 30), row * 30)
    content = BytesIO()
    grays.save(content, "TIFF")
    seen = preview(client, sent(client, content.getvalue())["id"]).convert("L")
    assert [seen.getpixel((x, 15)) for x in (15, 45, 75)] == pytest.approx(
        [19, 128, 234], abs=3
    )


def test_a_large_preview_has_4096_pixels_at_most(client: TestClient) -> None:
    content = BytesIO()
    Image.new("RGB", (5000, 1000)).save(content, "TIFF")
    told = sent(client, content.getvalue(), "Wide.tif")
    assert (told["width"], told["height"]) == (5000, 1000)
    assert preview(client, told["id"]).size == (4096, 819)


def test_a_preview_is_in_common_colors(client: TestClient) -> None:
    """With a profile in which red and blue have changed places, red is seen as blue."""
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    for one, other in ((b"rXYZ", b"...."), (b"bXYZ", b"rXYZ"), (b"....", b"bXYZ")):
        profile = profile.replace(one, other, 1)
    content = BytesIO()
    red = Image.new("RGB", (40, 40), (220, 10, 10))
    red.save(content, "TIFF", icc_profile=profile)
    seen = preview(client, sent(client, content.getvalue())["id"])
    seen_red, _, seen_blue = seen.convert("RGB").getpixel((20, 20))
    assert seen_blue > 150 > seen_red
    assert "icc_profile" not in seen.info


@pytest.mark.parametrize("format", ["GIF", "WEBP", "PNG"])
def test_a_moving_picture_is_told(client: TestClient, format: str) -> None:
    images = [Image.new("RGB", (40, 30), color) for color in ("red", "blue")]
    content = BytesIO()
    images[0].save(content, format, save_all=True, append_images=images[1:])
    assert sent(client, content.getvalue())["moves"] is True


def test_several_pages_do_not_move(client: TestClient) -> None:
    pages = [Image.new("RGB", (40, 30), color) for color in ("red", "blue")]
    content = BytesIO()
    pages[0].save(content, "TIFF", save_all=True, append_images=pages[1:])
    assert sent(client, content.getvalue())["moves"] is False


def test_the_date_and_the_place_of_a_photo_are_told(client: TestClient) -> None:
    dated, placed = Image.Exif(), Image.Exif()
    dated.get_ifd(0x8769)[36867] = "2024:06:01 12:00:00"
    placed.get_ifd(0x8825).update({1: "N", 2: (52.0, 21.0, 0.0)})
    told = sent(client, picture(exif=dated))
    assert (told["has_date"], told["has_place"]) == (True, False)
    told = sent(client, picture(exif=placed))
    assert (told["has_date"], told["has_place"]) == (False, True)


@pytest.mark.parametrize(
    ("format", "exif", "xmp", "needs"),
    [
        ("JPEG", True, False, False),
        ("JPEG", False, False, False),
        ("PNG", True, False, True),
        ("WEBP", True, False, True),
        # Artwall follows it, and no browser does.
        ("JPEG", False, True, True),
    ],
)
def test_whether_browsers_need_the_preview_to_show_it_upright(
    client: TestClient, format: str, exif: bool, xmp: bool, needs: bool
) -> None:
    how: dict[str, Any] = {}
    if exif:
        how["exif"] = Image.Exif()
        how["exif"][274] = 6
    if xmp:
        how["xmp"] = b'<rdf:Description tiff:Orientation="6"/>'
    told = sent(client, picture(format, (320, 200), **how))
    assert told["needs_preview"] is needs
    assert (told["width"] == 200) is (exif or xmp)
