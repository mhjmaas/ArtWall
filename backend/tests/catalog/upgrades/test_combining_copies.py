"""What an update makes of copies that were artworks of their own, by what is in the
catalog alone: the art is not reachable in most of these tests."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import pytest

from artwall.core.config import Settings
from support.client import rescan
from support.copies import missing
from support.files import make_image
from support.old_catalogs import (
    FIRST,
    HASH,
    SECOND,
    THIRD,
    USER,
    WORK,
    OldCatalog,
    Upgrade,
    old_id,
    stored_work,
)
from support.tool_answers import answers

OTHER_HASH = "b" * 64


def places(work: dict[str, Any]) -> list[tuple[str, bool]]:
    return [(one["relative_path"], one["missing"]) for one in work["places"]]


def test_copies_become_one_artwork_with_every_place(upgraded: Upgrade) -> None:
    """It hangs in the first folder, a missing copy keeps its place, and other
    artwork stays as it was."""

    def fill(old: OldCatalog) -> None:
        old.add(SECOND, title="Zee", origins={"fields": {"title": USER}})
        old.add(FIRST)
        old.add("A/Boat_2.png")
        old.add("0/Boat.png", missing=True)
        old.add("B/Dune.png", OTHER_HASH, artist="Somebody", tags=["sand"])

    client = upgraded(fill)

    page = client.get("/api/art").json()
    assert (page["total"], page["works"]) == (2, 2)
    assert [one["id"] for one in page["items"]] == [WORK, f"sha256:{OTHER_HASH}"]
    work = stored_work(client, WORK)
    assert (work["title"], work["relative_path"]) == ("Zee", FIRST)
    assert places(work) == [
        (FIRST, False),
        ("A/Boat_2.png", False),
        (SECOND, False),
        ("0/Boat.png", True),
    ]
    dune = stored_work(client, f"sha256:{OTHER_HASH}")
    assert (dune["artist"], dune["tags"]) == ("Somebody", ["sand"])
    assert missing(client) == (0, 1)
    assert client.get("/api/scan/status").json()["count"] == 2


def test_present_copies_go_before_missing_ones(upgraded: Upgrade) -> None:
    """Also when a missing one is in an earlier folder, but only between equals."""

    def fill(old: OldCatalog) -> None:
        old.add(
            FIRST,
            missing=True,
            title="Missing",
            year=1,
            description="Kept.",
            favorite=1,
            tags=["sea"],
            origins={"fields": {"title": USER, "year": USER}},
        )
        old.add(SECOND, title="Present", year=2, origins={"fields": {"title": USER}})

    work = stored_work(upgraded(fill), WORK)

    assert (work["title"], work["year"]) == ("Present", 1)
    assert (work["description"], work["favorite"], work["tags"]) == (
        "Kept.",
        True,
        ["sea"],
    )
    assert places(work) == [(SECOND, False), (FIRST, True)]


def test_copies_that_are_all_missing_become_one_missing_work(
    upgraded: Upgrade, drive_settings: Settings, tmp_path: Path
) -> None:
    """Which gets everything back when one of its files returns."""
    picture = tmp_path / "Boat.png"
    make_image(picture, (1, 2, 3))
    sha256 = hashlib.sha256(picture.read_bytes()).hexdigest()

    def fill(old: OldCatalog) -> None:
        old.add(FIRST, sha256, missing=True, title="Mine", favorite=1)
        old.add(
            SECOND,
            sha256,
            missing=True,
            artist="Jan",
            origins={"fields": {"artist": USER}},
        )
        old.add("Stays.png", OTHER_HASH)

    client = upgraded(fill)
    assert missing(client) == (1, 0)
    # At once, so that no scan finds the folder without it.
    returning = tmp_path / "B"
    returning.mkdir()
    shutil.copy(picture, returning)
    returning.rename(drive_settings.art_root / "B")

    rescan(client)

    work = stored_work(client, f"sha256:{sha256}")
    assert (work["title"], work["artist"], work["favorite"]) == ("Mine", "Jan", True)
    assert places(work) == [(SECOND, False), (FIRST, True)]
    # The other work is missing now.
    assert missing(client) == (1, 1)


@pytest.mark.parametrize(
    ("marks", "own", "expected"),
    [
        ({"A": "art", "B": "other", "C": "ai-image"}, {}, ("ai-image", "ai-image")),
        ({"A": "art", "B": "other"}, {}, ("other", "other")),
        ({"A": "art"}, {}, ("art", "art")),
        ({"A": "art", "C": "ai-image"}, {SECOND: "art"}, ("art", "ai-image")),
        (
            {"A": "art"},
            {FIRST: "other", SECOND: "ai-image"},
            ("other", "art"),
        ),
        ({}, {}, ("other", "other")),
    ],
)
def test_the_kind_follows_all_folders_unless_the_user_chose_one(
    upgraded: Upgrade,
    marks: dict[str, str],
    own: dict[str, str],
    expected: tuple[str, str],
) -> None:
    """The third copy is missing, and its folder counts."""

    def fill(old: OldCatalog) -> None:
        for folder, kind in marks.items():
            old.mark(folder, kind)
        for path in (FIRST, SECOND, THIRD):
            folder_kind = marks.get(path[0], "other")
            old.add(
                path,
                missing=path == THIRD,
                folder_kind=folder_kind,
                kind=own.get(path, folder_kind),
                origins={"fields": {"kind": USER}} if path in own else None,
            )

    work = stored_work(upgraded(fill), WORK)

    assert (work["kind"], work["folder_kind"]) == expected


def test_the_curator_gets_no_details_from_a_name_outside_the_art_folders(
    upgraded: Upgrade,
) -> None:
    """Also when the file that told them had another name since."""
    hidden = "Downloads/IMG_1.png"

    def fill(catalog: OldCatalog) -> None:
        catalog.mark("Paintings", "art")
        told = catalog.add(hidden, title="Private Beach", artist="Anna Secret")
        catalog.connection.execute(
            "INSERT INTO former_ids (former_id, artwork_id) VALUES (?, ?)",
            (old_id(HASH, "Downloads/Anna Secret - Private Beach.png"), told),
        )
        catalog.add("Paintings/Scan.png", kind="art")

    client = upgraded(fill)
    work = stored_work(client, WORK)
    assert (work["title"], work["artist"]) == ("Private Beach", "Anna Secret")

    [read] = answers(
        client.app.state.curator,  # type: ignore[attr-defined]
        [("read_artwork", {"id": WORK})],
    )
    assert (read["title"], read["artist"]) == ("Scan", None)
