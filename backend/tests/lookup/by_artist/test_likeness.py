"""Telling which picture shows the same work, also when it was changed on its way."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from PIL import Image, ImageEnhance

from artwall.lookup.by_artist.likeness import closeness, print_of
from support.paintings import as_file, landscape

Change = Callable[[Image.Image], Image.Image]


def recolored(image: Image.Image) -> Image.Image:
    lighter = ImageEnhance.Brightness(image).enhance(1.2)
    return ImageEnhance.Color(ImageEnhance.Contrast(lighter).enhance(0.8)).enhance(0.5)


def cut_to_16_by_9(image: Image.Image) -> Image.Image:
    height = image.width * 9 // 16
    return image.crop((0, 0, image.width, height))


def framed(image: Image.Image) -> Image.Image:
    frame = Image.new("RGB", (image.width + 120, image.height + 120), (80, 50, 20))
    frame.paste(image, (60, 60))
    return frame


def matted(image: Image.Image) -> Image.Image:
    mat = Image.new("RGB", (800, 450), (235, 232, 225))
    mat.paste(image, ((800 - image.width) // 2, (450 - image.height) // 2))
    return mat


@pytest.mark.parametrize(
    "change",
    [
        lambda image: image.resize((200, 150)),
        recolored,
        cut_to_16_by_9,
        lambda image: image.crop((40, 30, 440, 330)),
        lambda image: image.crop((150, 100, 420, 252)),
        framed,
        matted,
    ],
    ids=[
        "resized",
        "recolored",
        "cut to 16:9",
        "cut all around",
        "a small part",
        "framed",
        "matted",
    ],
)
def test_the_same_work_is_the_closest_after_a_change(change: Change) -> None:
    sources = [print_of(as_file(landscape(number))) for number in range(40)]

    for number in (3, 17, 31):
        own = print_of(as_file(change(landscape(number)), quality=40))
        scores = [closeness(own, source) for source in sources]
        assert scores.index(max(scores)) == number


def test_it_does_not_matter_which_of_the_two_was_cut() -> None:
    whole = [print_of(as_file(landscape(number))) for number in range(40)]
    cut = print_of(as_file(cut_to_16_by_9(landscape(5))))

    assert closeness(whole[5], cut) > max(
        closeness(other, cut) for number, other in enumerate(whole) if number != 5
    )


def test_another_work_by_the_same_artist_is_less_close() -> None:
    one, copy, other = (
        print_of(as_file(image))
        for image in (landscape(1), landscape(1, (480, 360)), landscape(2))
    )

    assert closeness(one, copy) == pytest.approx(1, abs=0.01)
    assert closeness(one, other) < 0.9


def test_a_picture_of_one_color_is_close_to_nothing() -> None:
    plain = print_of(as_file(Image.new("RGB", (300, 200), (120, 120, 120))))

    assert closeness(plain, print_of(as_file(landscape(1)))) == 0


def test_a_very_narrow_picture_can_be_compared() -> None:
    narrow = print_of(as_file(landscape(1, (4_000, 12))))

    assert -1 <= closeness(narrow, print_of(as_file(landscape(1)))) <= 1
