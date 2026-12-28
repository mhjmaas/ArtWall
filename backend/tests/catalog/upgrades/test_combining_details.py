"""Which details one artwork gets from the copies that were artworks of their own."""

from __future__ import annotations

from itertools import pairwise

import pytest

from support.old_catalogs import (
    CURATOR,
    FIRST,
    HASH,
    SECOND,
    SOURCE,
    USER,
    WORK,
    OldCatalog,
    Upgrade,
    old_id,
    stored_work,
)
from support.queue_requests import queue_status

Value = tuple[int | None, dict[str, str] | None]


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        # What the user filled in, then what the user cleared, then what the Curator
        # found, then what came from a file.
        ((1, None), (2, USER), (2, USER)),
        ((1, SOURCE), (2, USER), (2, USER)),
        ((1, CURATOR), (2, USER), (2, USER)),
        ((None, USER), (2, USER), (2, USER)),
        ((1, None), (None, USER), (None, USER)),
        ((1, SOURCE), (None, USER), (None, USER)),
        ((1, None), (2, SOURCE), (2, SOURCE)),
        ((1, None), (2, CURATOR), (2, CURATOR)),
        ((None, None), (2, None), (2, {"type": "file"})),
        ((None, None), (None, None), (None, None)),
        # Between equals, the copy in the first folder.
        ((1, USER), (2, USER), (1, USER)),
        ((1, SOURCE), (2, CURATOR), (1, SOURCE)),
        ((1, CURATOR), (2, SOURCE), (1, CURATOR)),
        ((1, None), (2, None), (1, {"type": "file"})),
    ],
)
def test_the_best_value_of_each_detail_is_kept(
    upgraded: Upgrade, first: Value, second: Value, expected: Value
) -> None:
    def fill(old: OldCatalog) -> None:
        for path, (year, origin) in ((SECOND, second), (FIRST, first)):
            old.add(
                path,
                year=year,
                origins={"fields": {"year": origin}} if origin else None,
            )

    work = stored_work(upgraded(fill), WORK)

    assert (work["year"], work["origins"]["year"]) == expected


def test_each_detail_comes_from_another_copy_when_that_is_better(
    upgraded: Upgrade,
) -> None:
    def fill(old: OldCatalog) -> None:
        old.add(
            FIRST,
            title="From the file",
            style="Cubism",
            description="Of the file.",
            origins={"fields": {"style": CURATOR}},
        )
        old.add(
            SECOND,
            title="Found",
            artist="Jan Étienne",
            style="Realism",
            description="Of the source.",
            origins={
                "fields": {"title": SOURCE, "style": USER, "description": CURATOR}
            },
        )

    client = upgraded(fill)

    work = stored_work(client, WORK)
    assert (work["title"], work["artist"]) == ("Found", "Jan Étienne")
    assert (work["style"], work["description"]) == ("Realism", "Of the source.")
    assert work["origins"]["title"] == SOURCE
    # The filters and the search follow.
    for found in ({"artist": "jan étienne"}, {"style": "realism"}, {"q": "found etie"}):
        assert client.get("/api/art", params=found).json()["total"] == 1, found
    for gone in ({"artist": "Artist unknown"}, {"style": "Cubism"}, {"q": "file"}):
        assert client.get("/api/art", params=gone).json()["total"] == 0, gone


def test_a_title_that_is_only_a_file_name_is_no_title(upgraded: Upgrade) -> None:
    """Neither when it is that of a name that the file had before."""

    def fill(old: OldCatalog) -> None:
        old.add("A/IMG 1.png", title="Old scan")
        old.connection.execute(
            "INSERT INTO former_ids VALUES (?, ?)",
            (old_id(HASH, "A/Old_scan.png"), old_id(HASH, "A/IMG 1.png")),
        )
        old.add(SECOND, title="From the sidecar")

    assert stored_work(upgraded(fill), WORK)["title"] == "From the sidecar"


def test_a_title_from_a_file_name_is_still_replaced_by_what_a_name_tells(
    upgraded: Upgrade,
) -> None:
    def fill(old: OldCatalog) -> None:
        old.add("A/IMG_1.png", title="IMG 1")
        old.add("B/Gustav Klimt - The Kiss.png", title="Gustav Klimt The Kiss")

    client = upgraded(fill)
    assert stored_work(client, WORK)["title"] == "IMG 1"

    client.put("/api/file-names", json={"read": True}).raise_for_status()

    work = stored_work(client, WORK)
    assert (work["title"], work["artist"]) == ("The Kiss", "Gustav Klimt")


def test_what_the_user_chose_from_a_source_counts_as_filled_in(
    upgraded: Upgrade,
) -> None:
    """That is a value from a source in a copy that the user checked. What the user
    typed goes before it, because the Curator can also have found it."""

    def fill(old: OldCatalog) -> None:
        old.add(
            FIRST,
            artist=None,
            year=1,
            origins={"fields": {"artist": USER, "year": USER}},
        )
        old.add(
            SECOND,
            artist="Chosen",
            year=2,
            curation_status="checked-by-you",
            origins={"fields": {"artist": SOURCE, "year": SOURCE}},
        )

    work = stored_work(upgraded(fill), WORK)

    assert (work["artist"], work["year"]) == ("Chosen", 1)


@pytest.mark.parametrize("liked", [FIRST, SECOND])
def test_one_favorite_makes_it_a_favorite(upgraded: Upgrade, liked: str) -> None:
    def fill(old: OldCatalog) -> None:
        for path in (FIRST, SECOND):
            old.add(path, favorite=int(path == liked))

    client = upgraded(fill)

    assert client.get("/api/art", params={"favorite": True}).json()["total"] == 1


@pytest.mark.parametrize("names", ["tags", "collections"])
def test_it_keeps_the_names_of_all_but_those_that_the_user_removed(
    upgraded: Upgrade, names: str
) -> None:
    """One that the user added to another copy stays."""
    removed = f"removed_{names}"

    def fill(old: OldCatalog) -> None:
        old.add(
            FIRST,
            **{names: ["Sea", "Boats"], removed: ["Found", "Added", "Filed"]},
            origins={names: {"Boats": CURATOR}},
        )
        old.add(
            SECOND,
            **{names: ["boats", "Added", "Found", "Filed", "Evening"], removed: ["X"]},
            origins={names: {"Added": USER, "Found": CURATOR, "boats": USER}},
        )

    client = upgraded(fill)

    work = stored_work(client, WORK)
    assert [name.lower() for name in work[names]] == [
        "sea",
        "boats",
        "added",
        "evening",
    ]
    assert sorted(work[removed]) == ["Filed", "Found", "X"]
    origins = {name.lower(): one for name, one in work["origins"][names].items()}
    assert (origins["boats"], origins["added"]) == (USER, USER)
    assert origins["evening"] == {"type": "file"}
    if names == "tags":
        for tag, total in (("evening", 1), ("found", 0)):
            found = client.get("/api/art", params={"tag": tag}).json()
            assert found["total"] == total


STATUSES = ["checked-by-you", "curated", "waiting", "unable-to-match", "not-curated"]


@pytest.mark.parametrize(("better", "worse"), list(pairwise(STATUSES)))
def test_the_status_that_is_furthest_wins_with_its_notes(
    upgraded: Upgrade, better: str, worse: str
) -> None:
    def fill(old: OldCatalog) -> None:
        old.mark("", "art")
        for path, status in ((FIRST, worse), (SECOND, better)):
            artwork_id = old.add(
                path,
                kind="art",
                folder_kind="art",
                curation_status=status,
                curators_notes=f"Notes of {status}",
                curator_steps=[f"Step of {status}"],
            )
            if status == "waiting":
                old.wait(artwork_id)

    client = upgraded(fill)

    work = stored_work(client, WORK)
    assert work["curation_status"] == better
    assert work["curators_notes"] == f"Notes of {better}"
    assert work["curator_steps"] == [f"Step of {better}"]
    waiting = queue_status(client)["counts"]["waiting"]
    assert waiting == (1 if better == "waiting" else 0)
