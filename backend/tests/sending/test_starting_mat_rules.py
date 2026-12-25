"""The rules for what a work starts with, by its shape and what the TV lists."""

from __future__ import annotations

from dataclasses import replace

import pytest

from artwall.artworks.record import ArtworkRecord
from artwall.sending.frames.mats import described
from artwall.sending.frames.records import Mats, SentWork, StoredFrame
from artwall.sending.frames.starting_mat import remembered_mat, start_mat
from artwall.sending.sender import Mat, MatColor, MatType


def listed(types: str, colors: str) -> Mats:
    """Return the mats that a TV lists, in its order."""
    return Mats(
        tuple(MatType(id_, id_, 10) for id_ in types.split()),
        tuple(MatColor(id_, id_, "#808080") for id_ in colors.split()),
    )


FRAME = StoredFrame(
    id="frame",
    name="Frame",
    address="192.168.1.50",
    port=8001,
    encrypted=False,
    device_id=None,
    tv_name="Frame",
    model=None,
    mac=None,
    screen=(3840, 2160),
    mats=listed("modernwide shadowbox", "navy polar"),
)
DEFAULT = Mat("shadowbox", "polar")


def work(
    width: int | None = 300, height: int | None = 400, orientation: int | None = None
) -> ArtworkRecord:
    """Return a work of this size, as it is stored."""
    return ArtworkRecord(
        id="work",
        sha256="work",
        relative_path="work.jpg",
        title="Work",
        artist=None,
        year=None,
        width=width,
        height=height,
        orientation=orientation,
        format=None,
        file_size=0,
        modified_at=0,
    )


def sent(mat: str, at: float = 1, counts: bool = True) -> SentWork:
    """Return the work as it was sent to the Frame."""
    return SentWork(f"{mat}-{at}", "work", "work", mat, at, mat_counts=counts)


@pytest.mark.parametrize(
    ("width", "height", "orientation", "bare"),
    [
        (3840, 2160, None, True),
        (1920, 1088, None, True),
        (1792, 1024, None, True),
        (1344, 768, None, True),
        (1920, 1200, None, False),
        (3024, 4032, None, False),
        (500, 500, None, False),
        (3000, 1000, None, False),
        (1080, 1920, 6, True),
        (1920, 1080, 6, False),
        (1920, 1080, 3, True),
        (None, None, None, True),
    ],
)
def test_only_a_work_that_does_not_fit_starts_with_a_mat(
    width: int | None, height: int | None, orientation: int | None, bare: bool
) -> None:
    """By its size as it is seen. One of unknown size starts without."""
    start = start_mat(FRAME, work(width, height, orientation))

    assert start == (None if bare else DEFAULT)


@pytest.mark.parametrize(
    ("last", "start"),
    [
        (Mat("modernwide", "navy"), Mat("modernwide", "navy")),
        (Mat("gone", "navy"), Mat("shadowbox", "navy")),
        (Mat("modernwide", "gone"), Mat("modernwide", "polar")),
        (Mat("gone", "gone"), DEFAULT),
    ],
)
def test_only_the_part_that_the_tv_no_longer_lists_falls_back(
    last: Mat, start: Mat
) -> None:
    frame = replace(FRAME, last_mat=last)

    assert remembered_mat(frame) == start
    assert start_mat(frame, work()) == start
    on_frame = replace(FRAME, sent=(sent(f"{last.type}_{last.color}"),))
    assert start_mat(on_frame, work()) == start
    assert start_mat(frame, None) == start


def test_a_tv_without_shadowbox_or_polar_starts_with_its_first() -> None:
    frame = replace(FRAME, mats=listed("flexible modern", "sage navy"))

    assert start_mat(frame, work()) == Mat("flexible", "sage")


@pytest.mark.parametrize(
    ("mats", "status"),
    [
        (None, "unknown"),
        (Mats(), "none"),
        (listed("shadowbox", ""), "none"),
        (listed("", "polar"), "none"),
    ],
)
def test_without_mats_every_work_starts_on_black(
    mats: Mats | None, status: str
) -> None:
    """Also when a mat is remembered. One list alone offers nothing."""
    frame = replace(FRAME, mats=mats, last_mat=DEFAULT, sent=(sent("shadowbox_polar"),))

    assert start_mat(frame, work()) is None
    assert remembered_mat(frame) is None
    assert described(mats).mats_status == status


def test_the_latest_send_of_a_work_counts() -> None:
    """More than one can be on the Frame. None that a user chose counts too."""
    wide, bare = sent("modernwide_navy", 2), sent("none", 1)
    frame = replace(FRAME, last_mat=Mat("shadowbox", "navy"), sent=(wide, bare))

    assert start_mat(frame, work()) == Mat("modernwide", "navy")
    later = replace(frame, sent=(wide, replace(bare, sent_at=3)))
    assert start_mat(later, work()) is None


def test_a_mat_on_the_frame_that_matches_nothing_leaves_it_to_the_last_one() -> None:
    last = Mat("modernwide", "navy")
    frame = replace(FRAME, last_mat=last, sent=(sent("old_gone"),))

    assert start_mat(frame, work()) == last


def test_ids_with_the_character_that_joins_them_are_told_apart() -> None:
    mats = listed("dark dark_oak shadowbox", "oak_red red polar")
    frame = replace(FRAME, mats=mats)

    remembered = replace(frame, last_mat=Mat("dark_oak", "red"))
    assert start_mat(remembered, work()) == Mat("dark_oak", "red")
    on_frame = replace(frame, sent=(sent("shadowbox_oak_red"),))
    assert start_mat(on_frame, work()) == Mat("shadowbox", "oak_red")


def test_a_mat_that_was_not_shown_for_a_user_does_not_count() -> None:
    shown, failed = sent("modernwide_navy", 1), sent("shadowbox_navy", 2, counts=False)
    frame = replace(FRAME, sent=(shown, failed))

    assert start_mat(frame, work()) == Mat("modernwide", "navy")
