"""A crop looks as the picture did, whatever its colors are stored as."""

from __future__ import annotations

import zlib
from io import BytesIO
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageCms

from artwall.core.config import Settings
from support.crops import SRGB, WHOLE, as_file, color_at, crop_of


def profile_for(space: bytes) -> bytes:
    """Return the start of a profile that says it is for these colors."""
    return SRGB[:16] + space + SRGB[20:]


def see_through(image: Image.Image) -> Image.Image:
    """Make the left half of a picture transparent."""
    alpha = Image.new("L", image.size, 255)
    alpha.paste(0, (0, 0, image.width // 2, image.height))
    image.putalpha(alpha)
    return image


def with_a_palette() -> bytes:
    image = Image.new("P", (160, 90), 1)
    image.putpalette([255, 255, 255, 200, 100, 50])
    image.paste(0, (0, 0, 80, 90))
    return as_file(image, transparency=0, icc_profile=SRGB)


def in_sixteen_bits(format: str, left: int = 200 * 257, **saving: Any) -> bytes:
    image = Image.new("I;16", (160, 90), 150 * 257)
    # As a number, it would be told with one byte twice.
    image.paste(Image.new("I;16", (80, 90), left), (0, 0))
    return as_file(image, format, **saving)


def sixteen_bits_of_color(clear: tuple[int, int, int]) -> bytes:
    """Return a PNG with 16 bits for each color, which Pillow reads but cannot write.
    The color at the left is a transparent one."""

    def chunk(name: bytes, data: bytes) -> bytes:
        end = zlib.crc32(name + data).to_bytes(4)
        return len(data).to_bytes(4) + name + data + end

    left = b"".join(one.to_bytes(2) for one in clear)
    row = b"\0" + left * 80 + (150 * 257).to_bytes(2) * 3 * 80
    size = (160).to_bytes(4) + (90).to_bytes(4)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", size + bytes([16, 2, 0, 0, 0]))
        + chunk(b"tRNS", left)
        + chunk(b"IDAT", zlib.compress(row * 90))
        + chunk(b"IEND", b"")
    )


BLACK, ORANGE, GRAY = (0, 0, 0), (200, 100, 50), (150, 150, 150)


@pytest.mark.parametrize(
    ("content", "left", "right", "profile"),
    [
        (
            as_file(see_through(Image.new("RGB", (160, 90), ORANGE)), icc_profile=SRGB),
            BLACK,
            ORANGE,
            SRGB,
        ),
        (with_a_palette(), BLACK, ORANGE, SRGB),
        (as_file(see_through(Image.new("L", (160, 90), 150))), BLACK, GRAY, None),
        (in_sixteen_bits("PNG"), (200, 200, 200), GRAY, None),
        (in_sixteen_bits("TIFF"), (200, 200, 200), GRAY, None),
        # Of both bytes, and not only of one.
        (in_sixteen_bits("PNG", 0xC8D2, transparency=0xC8D2), BLACK, GRAY, None),
        (in_sixteen_bits("PNG", 0xD2D2, transparency=0x04D2), (210,) * 3, GRAY, None),
        (sixteen_bits_of_color((0xC8D2, 0x3412, 0x9977)), BLACK, GRAY, None),
        (
            as_file(Image.new("L", (160, 90), 150), icc_profile=profile_for(b"GRAY")),
            GRAY,
            GRAY,
            profile_for(b"GRAY"),
        ),
        # A profile for other colors than the picture has, which no browser follows.
        (
            as_file(Image.new("L", (160, 90), 150), icc_profile=SRGB),
            GRAY,
            GRAY,
            None,
        ),
        (
            as_file(Image.new("CMYK", (160, 90), (0, 255, 255, 0)), "JPEG"),
            (255, 0, 0),
            (255, 0, 0),
            None,
        ),
        (
            as_file(
                Image.new("CMYK", (160, 90), (0, 255, 255, 0)),
                "TIFF",
                icc_profile=profile_for(b"CMYK"),
            ),
            (255, 0, 0),
            (255, 0, 0),
            None,
        ),
        (as_file(Image.new("1", (160, 90), 1)), (255,) * 3, (255,) * 3, None),
    ],
    ids=[
        *("transparent", "palette", "gray-transparent", "16-bit", "16-bit-tiff"),
        *(
            "16-bit-transparent",
            "16-bit-half-alike",
            "16-bit-color",
            "gray-profile",
            "gray-other-profile",
            "cmyk",
        ),
        *("cmyk-profile", "black-and-white"),
    ],
)
def test_it_looks_as_the_picture_did_on_black(
    client: TestClient,
    settings: Settings,
    content: bytes,
    left: tuple[int, ...],
    right: tuple[int, ...],
    profile: bytes | None,
) -> None:
    image = crop_of(client, settings, content, **WHOLE)
    assert color_at(image, 0.2, 0.5) == pytest.approx(left, abs=4)
    assert color_at(image, 0.8, 0.5) == pytest.approx(right, abs=4)
    assert image.info.get("icc_profile") == profile


def seen_with(image: Image.Image, profile: bytes) -> tuple[int, ...]:
    """Return the color that a program shows which follows a profile."""
    shown = ImageCms.profileToProfile(
        image.convert("RGB"), BytesIO(profile), BytesIO(SRGB)
    )
    assert shown is not None
    return color_at(shown, 0.5, 0.5)


def test_colors_beyond_srgb_stay_what_they_are(
    client: TestClient, settings: Settings
) -> None:
    """As in a photo with Display P3. This profile has red and green in each other's
    place, so that following another one cannot go unnoticed."""
    other = SRGB.replace(b"rXYZ", b"tmp1").replace(b"gXYZ", b"rXYZ")
    other = other.replace(b"tmp1", b"gXYZ")
    image = Image.new("RGB", (160, 90), ORANGE)
    seen = seen_with(image, other)
    assert seen != pytest.approx(ORANGE, abs=20)
    crop = crop_of(client, settings, as_file(image, icc_profile=other), **WHOLE)
    assert crop.info["icc_profile"] == other
    assert seen_with(crop, crop.info["icc_profile"]) == pytest.approx(seen, abs=4)
