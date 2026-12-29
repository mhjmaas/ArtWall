"""Telling whether two pictures show the same work, by their small details.

Each picture has some hundreds of spots that are easy to find again, such as corners
and the ends of strokes, also when it is larger, lighter, or a little turned (SIFT).
When many spots of one picture are in the other as well, and all in the same places
towards each other, one is a copy of the other, or of a part of it. Pictures of works
that are only alike have a few by chance.

A soft picture, such as one of a clear evening sky, has too few spots to tell.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageOps

from artwall.lookup.results.picture import opened_picture

SAME_WORK = 10
"""From so many shared details on, two pictures are of the same work. With real
pictures from Wikimedia Commons, the same works shared 58 or more, and others at most
5, also Van Gogh's other versions of the same painting."""
_EDGE = 500
"""The longest edge of the picture that details are looked for in."""
_MOST = 500
"""How many details are kept of a picture, the clearest."""
_LEAST_CONTRAST = 0.02
"""How much a spot stands out, so that soft paintings have some too."""
_MARKS = 128
"""How many numbers describe a spot."""
_CLEARLY_BETTER = 0.75
"""How much closer the best spot has to be than the second best, to be the same."""
_LEAST_TO_PLACE = 5
"""With fewer, any two pictures have a way to lie on each other."""
_OFF = 5.0
"""How far from its place a spot may be, in points of the picture."""
_SAME_SPOT = 6
"""Spots this near to each other count once, because one stroke can have several."""
_MOST_LARGER = 7.0
"""How many times as large one picture may be as the other."""
_SPOT = np.dtype([("place", "<f4", (2,)), ("marks", "u1", (_MARKS,))])


@dataclass(frozen=True)
class Details:
    """The spots of a picture: where they are, and what they look like."""

    places: NDArray[np.float32]
    marks: NDArray[np.float32]

    def to_bytes(self) -> bytes:
        """Return them as they are kept, about 70KB at most."""
        spots = np.zeros(len(self.places), _SPOT)
        spots["place"], spots["marks"] = self.places, self.marks
        return spots.tobytes()


def details_from(content: bytes) -> Details | None:
    """Read the details that were kept, or return None when they are damaged."""
    if len(content) % _SPOT.itemsize:
        return None
    spots = np.frombuffer(content, _SPOT)
    if not np.isfinite(spots["place"]).all():
        return None
    return Details(spots["place"].copy(), spots["marks"].astype(np.float32))


def details_of(content: bytes) -> Details:
    """Return the details of a picture from elsewhere. Raises
    UnusablePictureError."""
    with opened_picture(content) as opened:
        opened.draft("L", (_EDGE, _EDGE))  # A JPEG loads faster.
        return details_of_image(opened)


def details_of_image(image: Image.Image) -> Details:
    """Return the details of a picture that is open."""
    gray = ImageOps.exif_transpose(image).convert("L")
    gray.thumbnail((_EDGE, _EDGE), Image.Resampling.LANCZOS)
    finder = cv2.SIFT.create(nfeatures=_MOST, contrastThreshold=_LEAST_CONTRAST)
    spots, marks = finder.detectAndCompute(np.asarray(gray), None)
    if marks is None or not spots:
        return Details(np.empty((0, 2), np.float32), np.empty((0, _MARKS), np.float32))
    places = np.array([spot.pt for spot in spots], np.float32)
    # It can find a few more than it is asked for, when they are equally clear.
    return Details(places[:_MOST], marks[:_MOST].astype(np.float32))


def shared_details(one: Details, other: Details) -> int:
    """Return how many details two pictures share, in the same places towards each
    other."""
    if min(len(one.places), len(other.places)) < _LEAST_TO_PLACE:
        return 0
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(one.marks, other.marks, k=2)
    alike = [
        best
        for best, second in pairs
        if best.distance < _CLEARLY_BETTER * second.distance
    ]
    if len(alike) < _LEAST_TO_PLACE:
        return 0
    here = one.places[[pair.queryIdx for pair in alike]]
    there = other.places[[pair.trainIdx for pair in alike]]
    # The way to lay one picture on the other that most spots agree on.
    way, agree = cv2.estimateAffinePartial2D(
        here, there, method=cv2.RANSAC, ransacReprojThreshold=_OFF, maxIters=500
    )
    if way is None:
        return 0
    larger = math.hypot(way[0, 0], way[1, 0])
    if not 1 / _MOST_LARGER < larger < _MOST_LARGER:
        return 0
    agreed = agree.ravel() == 1
    return min(_apart(here[agreed]), _apart(there[agreed]))


def _apart(places: NDArray[np.float32]) -> int:
    """Return how many places there are, with those next to each other as one."""
    return len({(int(x // _SAME_SPOT), int(y // _SAME_SPOT)) for x, y in places})
