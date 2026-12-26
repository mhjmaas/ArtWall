"""Cutting the part that a user chose out of a picture to add, as a file of its own."""

from __future__ import annotations

import filecmp
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from PIL import Image, ImageOps

from artwall.adding.exceptions import crop_refused
from artwall.sending.picture import in_common_colors, on_ground

_QUALITY = 95
# What is seen through a picture that a Frame shows without a mat.
_BLACK = "#000000"
# How far numbers that were worked out in another way can be off.
_SLACK = 1e-6


@dataclass(frozen=True)
class Crop:
    """The part of a picture that stays, as parts of it from 0 to 1 while it is
    upright. The page may have cropped a preview, which has other pixels."""

    left: float
    top: float
    width: float
    height: float

    def box(self, width: int, height: int) -> tuple[int, int, int, int]:
        """Return the pixels to cut out of a picture of this size: 16 by 9, times the
        largest whole number that fits, around the same middle. One pixel more or less
        would give a black line on a Frame.

        Raises SavingProblemError for a part that is not inside, not 16:9, or too small.
        The page tells the same size, in frontend/src/features/adding/crop/geometry.ts."""
        parts = (self.left, self.top, self.width, self.height)
        if (
            not all(map(isfinite, parts))
            or min(self.left, self.top) < -_SLACK
            or self.left + self.width > 1 + _SLACK
            or self.top + self.height > 1 + _SLACK
        ):
            raise crop_refused()
        wide, high = self.width * width, self.height * height
        times = int(min(wide / 16, high / 9) + _SLACK)
        if times < 1 or abs(wide - high * 16 / 9) >= 1:
            raise crop_refused()
        cut_width, cut_height = 16 * times, 9 * times
        left = round(self.left * width + (wide - cut_width) / 2)
        top = round(self.top * height + (high - cut_height) / 2)
        left = min(max(left, 0), width - cut_width)
        top = min(max(top, 0), height - cut_height)
        return left, top, left + cut_width, top + cut_height


def write_crop(original: Path, crop: Crop, target: Path) -> None:
    """Write the part of a picture as a JPEG with nothing else of it but its color
    profile. The same part always gives the same bytes.

    It can take 500 MB of memory, so make one at a time."""
    with Image.open(original) as opened:
        upright = ImageOps.exif_transpose(opened)
    image, profile = _as_seen(upright.crop(crop.box(*upright.size)))
    # Pillow would write a comment, among others.
    image.info = {}
    _save(image, target, profile)
    if filecmp.cmp(original, target, shallow=False):
        # An earlier crop that is kept as large can give its own bytes again, but this
        # is a work of its own.
        _save(image, target, profile, progressive=True)


def _save(
    image: Image.Image, target: Path, profile: bytes | None, progressive: bool = False
) -> None:
    image.save(
        target,
        "JPEG",
        quality=_QUALITY,
        subsampling=0,
        icc_profile=profile,
        progressive=progressive,
    )


def _as_seen(image: Image.Image) -> tuple[Image.Image, bytes | None]:
    """Return a picture in colors that a JPEG can have, and the profile that they need.
    One for other colors than those is worse than none."""
    profile = image.info.get("icc_profile")
    made_for = profile[16:20] if profile else None
    if image.mode == "CMYK":
        # Few programs show such a JPEG right.
        return on_ground(in_common_colors(image), _BLACK), None
    is_gray = image.mode[0] in "1LIF" and image.mode != "LAB"
    seen = on_ground(image, _BLACK)
    if is_gray:
        return seen.convert("L"), profile if made_for == b"GRAY" else None
    fits = made_for == b"RGB " and image.mode != "LAB"
    return seen, profile if fits else None
