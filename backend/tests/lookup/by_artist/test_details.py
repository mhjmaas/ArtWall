"""Telling the same work from one that is only alike, by the details of the pictures."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest
from PIL import Image, ImageEnhance

from artwall.lookup.by_artist.details import (
    SAME_WORK,
    details_from,
    details_of,
    shared_details,
)
from artwall.lookup.results.picture import UnusablePictureError
from support.paintings import as_file, brushwork

Change = Callable[[Image.Image], Image.Image]


def framed(image: Image.Image) -> Image.Image:
    """Hang it in a frame with a grain, which is not of one shade."""
    width, height = image.width + 200, image.height + 200
    grain = np.random.default_rng(1).integers(60, 140, (height, width), np.uint8)
    frame = Image.fromarray(grain).convert("RGB")
    frame.paste(image, (100, 100))
    return frame


def tilted(image: Image.Image) -> Image.Image:
    return image.rotate(3, Image.Resampling.BICUBIC).crop((60, 60, 900, 660))


def recolored(image: Image.Image) -> Image.Image:
    return ImageEnhance.Contrast(ImageEnhance.Brightness(image).enhance(0.8)).enhance(
        0.8
    )


@pytest.mark.parametrize(
    "change",
    [
        lambda image: image.resize((400, 300)),
        lambda image: image.crop((0, 90, 960, 630)),
        lambda image: image.crop((150, 120, 822, 498)),
        framed,
        tilted,
        recolored,
    ],
    ids=["resized", "cut to 16:9", "cut all around", "framed", "tilted", "recolored"],
)
def test_the_same_work_is_recognized_after_a_change(change: Change) -> None:
    for number in (3, 17, 31):
        whole = brushwork(number)
        own = details_of(as_file(change(whole), quality=60))
        assert shared_details(own, details_of(as_file(whole))) >= SAME_WORK
        assert shared_details(details_of(as_file(whole)), own) >= SAME_WORK


def test_other_works_by_the_same_artist_are_not() -> None:
    works = [details_of(as_file(brushwork(number))) for number in range(15)]

    for number, one in enumerate(works):
        for other in works[number + 1 :]:
            assert shared_details(one, other) < SAME_WORK


def test_a_picture_of_one_color_has_nothing_in_common_with_any() -> None:
    plain = details_of(as_file(Image.new("RGB", (300, 200), (120, 120, 120))))

    assert shared_details(plain, plain) == 0
    assert shared_details(plain, details_of(as_file(brushwork(1)))) == 0
    assert details_from(plain.to_bytes()) is not None


def test_details_are_the_same_after_they_were_kept() -> None:
    one = details_of(as_file(brushwork(1)))
    kept = details_from(one.to_bytes())

    assert kept is not None
    assert len(one.to_bytes()) <= 500 * 136
    assert shared_details(kept, one) == shared_details(one, one) >= SAME_WORK


def test_damaged_details_are_none() -> None:
    assert details_from(b"damaged") is None


def test_what_is_no_picture_is_told() -> None:
    with pytest.raises(UnusablePictureError):
        details_of(b"no picture")
