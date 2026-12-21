"""Coverage for the picture that a Frame gets, from originals of every sort."""

from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image, ImageCms

from artwall.sending import picture
from artwall.sending.picture import ready_picture

SCREEN = (3840, 2160)


def stored(image: Image.Image, format: str = "PNG", **options: object) -> bytes:
    """Return a picture as a file holds it."""
    file = BytesIO()
    image.save(file, format, **options)
    return file.getvalue()


def opened(original: bytes, mat_color: str | None = None) -> Image.Image:
    """Return what the TV gets."""
    ready = ready_picture(original, SCREEN, mat_color)
    image = Image.open(BytesIO(ready.data))
    assert (image.format, image.mode) == ("JPEG", "RGB")
    assert image.size == (ready.width, ready.height)
    return image


@pytest.mark.parametrize("size", [(8000, 3000), (6000, 6000), (3000, 9000)])
def test_a_large_original_is_no_larger_than_the_screen(size: tuple[int, int]) -> None:
    """And still whole, in its own shape."""
    image = opened(stored(Image.new("RGB", size, "teal"), "JPEG"), "#e8e6e7")

    assert image.width <= SCREEN[0] and image.height <= SCREEN[1]
    assert image.width == SCREEN[0] or image.height == SCREEN[1]
    assert image.width / image.height == pytest.approx(size[0] / size[1], abs=0.01)


def test_a_picture_that_was_taken_on_its_side_is_upright() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6
    original = stored(Image.new("RGB", (400, 200), "teal"), "JPEG", exif=exif)

    assert opened(original, "#e8e6e7").size == (200, 400)


def test_what_shows_through_is_the_mat_or_black() -> None:
    original = stored(Image.new("RGBA", (160, 90), (255, 0, 0, 0)))

    assert opened(original).getpixel((800, 800)) == (0, 0, 0)
    mat = opened(original, "#62272e").getpixel((80, 45))
    assert mat == pytest.approx((0x62, 0x27, 0x2E), abs=4)


@pytest.mark.parametrize("mode", ["L", "P", "CMYK", "I;16", "1", "LA"])
def test_every_kind_of_picture_becomes_a_jpeg(mode: str) -> None:
    format = "TIFF" if mode in ("CMYK", "I;16") else "PNG"
    assert opened(stored(Image.new(mode, (160, 90)), format)).size == SCREEN


def test_a_profile_is_applied_and_a_broken_one_ignored() -> None:
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    for icc in (profile, b"no profile"):
        original = stored(Image.new("RGB", (160, 90), (200, 60, 40)), icc_profile=icc)
        color = opened(original).getpixel((1920, 1080))
        assert color == pytest.approx((200, 60, 40), abs=4)


def test_it_stays_below_the_size_that_every_frame_takes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    noise = Image.effect_noise((1600, 900), 90).convert("RGB")
    best = len(ready_picture(stored(noise), SCREEN, "#000000").data)
    monkeypatch.setattr(picture, "MAX_BYTES", best // 2)

    assert len(ready_picture(stored(noise), SCREEN, "#000000").data) <= best // 2
