"""Which works go into one task: one each, or a few by the same artist."""

from __future__ import annotations

from artwall.artworks.record import ArtworkRecord
from artwall.curator.curating.task import TOGETHER, grouped


def work(number: int, artist: str | None) -> ArtworkRecord:
    return ArtworkRecord(
        id=f"work-{number}",
        sha256="0",
        relative_path=f"{number}.jpg",
        title=f"Work {number}",
        artist=artist,
        year=None,
        width=None,
        height=None,
        orientation=None,
        format=None,
        file_size=1,
        modified_at=0,
    )


WORKS = [
    work(1, "Paul Signac"),
    work(2, "Claude Monet"),
    work(3, "paul  signac"),
    work(4, None),
    work(5, None),
    *(work(number, "Claude Monet") for number in range(6, 11)),
]


def test_one_work_per_task_is_how_the_curator_works_at_first() -> None:
    assert TOGETHER == "one"
    assert grouped(WORKS) == [(one.id,) for one in WORKS]


def test_a_few_works_by_the_same_artist_go_together() -> None:
    assert grouped(WORKS, "by-artist") == [
        ("work-1", "work-3"),
        ("work-2", "work-6", "work-7", "work-8"),
        ("work-4",),
        ("work-5",),
        ("work-9", "work-10"),
    ]
