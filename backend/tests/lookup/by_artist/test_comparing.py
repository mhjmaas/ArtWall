"""Finding the listed works whose pictures are closest to the user's picture."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.by_artist import comparing as by_artist_comparing
from artwall.lookup.by_artist.comparing import Compared, compare
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.source import STARTING_SOURCES, Limits, Source
from support.fake_source import Answer, Museum, open_museum
from support.lookup_requests import NO_WIKIDATA
from support.paintings import as_file, brushwork

QUICK = Limits(per_minute=600_000, at_once=4)
MUSEUM = replace(STARTING_SOURCES[0], limits=QUICK)
OTHER = replace(STARTING_SOURCES[1], limits=QUICK)
Compare = Callable[..., Compared]
Work = tuple[Source, SourceResult]


@pytest.fixture
def pictures() -> Iterator[Museum]:
    """A server with the pictures of 12 works."""
    with open_museum() as server:
        for number in range(12):
            server.answers[f"/{number}.jpg"] = Answer(as_file(brushwork(number)))
        yield server


@pytest.fixture
def comparing(tmp_path: Path) -> Compare:
    """Compare as after a restart each time: only what is in files is known."""

    def run(
        picture: bytes,
        works: list[tuple[Source, SourceResult]],
        seconds: float = 20,
        **more: Any,
    ) -> Compared:
        courtesy = Courtesy(tmp_path, NO_WIKIDATA)
        return asyncio.run(compare(picture, works, courtesy, seconds=seconds, **more))

    return run


def at(server: Museum, path: str | None, source: Source = MUSEUM) -> Work:
    result = SourceResult(
        title=path,
        artist=None,
        year=None,
        style=None,
        description=None,
        tags=(),
        picture=path and server.base + path,
        link=None,
    )
    return source, result


def test_the_closest_come_first(comparing: Compare, pictures: Museum) -> None:
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]
    own = as_file(brushwork(7).resize((200, 150)), quality=40)

    found = comparing(own, works)

    assert found.closest[0].number == 7
    assert found.closest[0].closeness > 0.95
    scores = [one.closeness for one in found.closest]
    assert scores == sorted(scores, reverse=True)
    assert (len(found.closest), found.without_picture, found.left) == (12, 0, 0)


def test_what_could_not_be_compared_is_counted(
    comparing: Compare, pictures: Museum
) -> None:
    pictures.answers["/text.jpg"] = Answer(b"no picture")
    works = [
        at(pictures, "/1.jpg"),
        at(pictures, None),
        at(pictures, "/text.jpg"),
        at(pictures, "/gone.jpg"),
    ]

    found = comparing(as_file(brushwork(1)), works)

    assert [one.number for one in found.closest] == [0]
    assert (found.without_picture, found.unusable, found.left) == (1, 2, 0)


def test_pictures_are_asked_for_once(
    comparing: Compare, pictures: Museum, tmp_path: Path
) -> None:
    """Only what is needed to compare them is kept, not the pictures."""
    pictures.answers["/text.jpg"] = Answer(b"no picture")
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]
    works.append(at(pictures, "/text.jpg"))
    first = comparing(as_file(brushwork(1)), works)

    assert comparing(as_file(brushwork(1)), works) == first
    assert len(pictures.requests) == 13
    kept = list(tmp_path.glob("source-answers/*"))
    assert sum(one.stat().st_size for one in kept) < 13 * 75_000


def test_without_enough_time_the_rest_is_left_for_the_next_time(
    comparing: Compare, pictures: Museum
) -> None:
    slow = replace(MUSEUM, limits=Limits(per_minute=2, at_once=1))
    works = [at(pictures, f"/{number}.jpg", slow) for number in range(12)]
    own = as_file(brushwork(11))

    first = comparing(own, works, seconds=2)  # The second would come after 30.
    assert (len(first.closest), first.left) == (1, 11)

    quick = [(MUSEUM, result) for _, result in works]
    done = comparing(own, quick)
    assert (done.left, done.closest[0].number) == (0, 11)
    assert len(pictures.requests) == 12


def test_a_few_missing_pictures_do_not_keep_the_rest_from_being_compared(
    comparing: Compare, pictures: Museum
) -> None:
    """They are asked for again each time, so they must not look like a source that
    refuses all of them."""
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]
    gone = [at(pictures, f"/gone/{number}.jpg") for number in range(8)]
    own = as_file(brushwork(9))
    comparing(own, [*works[:2], *gone])

    found = comparing(own, [*gone, *works])

    assert found.closest[0].number == 17
    assert (len(found.closest), found.unusable, found.left) == (12, 8, 0)


def test_two_comparisons_at_once_share_what_they_fetch(
    tmp_path: Path, pictures: Museum
) -> None:
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]

    async def both() -> list[Compared]:
        courtesy = Courtesy(tmp_path, NO_WIKIDATA)
        own = as_file(brushwork(1))
        return await asyncio.gather(
            *(compare(own, works, courtesy, seconds=20) for _ in range(2))
        )

    first, second = asyncio.run(both())

    assert first.closest == second.closest
    assert len(pictures.requests) == 12


def test_a_source_that_refuses_its_pictures_is_not_asked_for_all(
    comparing: Compare, pictures: Museum
) -> None:
    """The Art Institute of Chicago does so. Another source goes on."""
    refused = [at(pictures, f"/refused/{number}.jpg") for number in range(40)]
    for number in range(40):
        pictures.answers[f"/refused/{number}.jpg"] = Answer(b"", 403)
    works = [*refused, *(at(pictures, f"/{n}.jpg", OTHER) for n in range(12))]

    found = comparing(as_file(brushwork(3)), works)

    assert found.closest[0].number == 43
    assert (found.unusable, found.left) == (40, 0)
    assert len([path for path in pictures.paths if "refused" in path]) < 10


def test_it_can_stop_when_it_recognizes_the_work(
    comparing: Compare, pictures: Museum
) -> None:
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]
    own = as_file(brushwork(4).resize((200, 150)), quality=40)

    first = comparing(own, works, passed=set())

    assert (first.recognized, first.closest[0].number) == ((4,), 4)
    assert [one.number for one in first.closest if one.same] == [4]
    assert (len(first.closest), first.left) == (5, 7)
    assert len(pictures.requests) == 5

    # It is known now, so nothing has to be fetched to find it again.
    assert comparing(own, works, passed=set()).recognized == (4,)
    assert len(pictures.requests) == 5


def test_it_goes_on_past_a_recognized_picture_that_was_looked_at(
    comparing: Compare, pictures: Museum
) -> None:
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]
    own = as_file(brushwork(4))

    done = comparing(own, works, passed={f"{pictures.base}/4.jpg"})

    assert (done.recognized, len(done.closest), done.left) == ((), 12, 0)


def test_it_tells_how_many_pictures_it_compared(
    comparing: Compare, pictures: Museum
) -> None:
    works = [at(pictures, f"/{number}.jpg") for number in range(3)]
    works += [at(pictures, "/gone.jpg"), at(pictures, None)]
    told: list[tuple[int, int]] = []

    comparing(as_file(brushwork(1)), works, on_compared=lambda *far: told.append(far))

    assert told == [(0, 4), (1, 4), (2, 4), (3, 4), (4, 4)]


def forget_details(data_dir: Path) -> None:
    """Remove the kept details, as when there is no room for them."""
    for path in data_dir.glob("source-answers/*.details"):
        path.unlink()


def test_details_that_were_not_kept_are_fetched_again_for_the_closest_only(
    comparing: Compare,
    pictures: Museum,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(by_artist_comparing, "CLOSEST_CHECKED", 3)
    works = [at(pictures, f"/{number}.jpg") for number in range(12)]
    own = as_file(brushwork(6).resize((200, 150)), quality=40)
    comparing(as_file(brushwork(1)), works)
    forget_details(tmp_path)

    found = comparing(own, works)

    assert (found.closest[0].number, found.closest[0].same) == (6, True)
    assert [close.checked for close in found.closest].count(True) == 3
    assert (len(found.closest), found.left) == (12, 0)
    assert len(pictures.requests) == 12 + 3


def test_a_picture_that_is_gone_since_stays_as_close_as_it_was(
    comparing: Compare, pictures: Museum, tmp_path: Path
) -> None:
    works = [at(pictures, f"/{number}.jpg") for number in range(3)]
    comparing(as_file(brushwork(1)), works)
    forget_details(tmp_path)
    pictures.answers.clear()

    found = comparing(as_file(brushwork(1)), works)

    assert (found.closest[0].number, found.closest[0].same) == (1, False)
    assert not any(close.checked for close in found.closest)
    assert (len(found.closest), found.unusable, found.left) == (3, 0, 0)


def test_damaged_details_are_fetched_again(
    comparing: Compare, pictures: Museum, tmp_path: Path
) -> None:
    works = [at(pictures, "/1.jpg")]
    comparing(as_file(brushwork(1)), works)
    [kept] = tmp_path.glob("source-answers/*.details")
    kept.write_bytes(b"damaged")

    assert comparing(as_file(brushwork(1)), works).closest[0].same
    assert len(pictures.requests) == 2
