"""What follows the artworks that an update combines: the Curator's queue, the
suggestions for the lists, and links to the IDs that they had."""

from __future__ import annotations

import sqlite3
from contextlib import closing

from artwall.core.config import Settings
from support.old_catalogs import OldCatalog, Upgrade, old_id, stored_work
from support.queue_requests import queue_status

HASH, OTHER_HASH = "a" * 64, "b" * 64
WORK = f"sha256:{HASH}"
FIRST, SECOND, THIRD = "A/Boat.png", "B/Boat.png", "C/Boat.png"


def test_a_waiting_work_that_is_no_art_with_its_copies_leaves_the_queue(
    upgraded: Upgrade,
) -> None:
    """It must not reach the model because one copy was in an art folder."""

    def fill(old: OldCatalog) -> None:
        old.mark("A", "art")
        old.mark("B", "ai-image")
        old.wait(old.add(FIRST, kind="art", folder_kind="art"))
        old.add(SECOND, missing=True, kind="ai-image", folder_kind="ai-image")

    client = upgraded(fill)

    work = stored_work(client, WORK)
    assert (work["kind"], work["curation_status"]) == ("ai-image", "not-curated")
    assert queue_status(client)["counts"]["waiting"] == 0


def test_what_waits_goes_along_once(
    upgraded: Upgrade, drive_settings: Settings
) -> None:
    """At the best place that one of the copies had, for all that they waited for."""

    def fill(old: OldCatalog) -> None:
        old.mark("", "art")
        art = {"kind": "art", "folder_kind": "art"}
        old.wait(old.add(FIRST, **art), place=2, choices='["style"]', tries=2)
        old.wait(
            old.add(SECOND, **art),
            place=1,
            added=3,
            choices='["tags"]',
            earlier="curated",
        )
        old.add(THIRD, **art, curation_status="unable-to-match")
        old.wait(old.add("D/Dune.png", OTHER_HASH, **art))

    client = upgraded(fill)

    assert queue_status(client)["counts"]["waiting"] == 2
    with closing(
        sqlite3.connect(drive_settings.data_dir / "catalog.sqlite3")
    ) as catalog:
        rows = catalog.execute(
            "SELECT artwork_id, place, added, tries, choices, earlier"
            " FROM curator_queue ORDER BY place"
        ).fetchall()
    assert rows == [
        (WORK, 1, 3, 0, '["style", "tags"]', "curated"),
        (f"sha256:{OTHER_HASH}", 2, 0, 0, None, "not-curated"),
    ]


def test_suggestions_count_the_work_once(upgraded: Upgrade) -> None:
    def fill(old: OldCatalog) -> None:
        copies = [old.add(FIRST), old.add(SECOND)]
        old.suggest("Pointillism", *copies, old.add("Dune.png", OTHER_HASH))

    client = upgraded(fill)

    suggestions = client.get("/api/lists/proposal").json()["suggestions"]
    [suggested] = suggestions["styles"]
    assert (suggested["name"], suggested["works"]) == ("Pointillism", 2)


def test_links_to_every_older_id_open_the_artwork(upgraded: Upgrade) -> None:
    """Those of its copies, wherever they were, and those from before a file
    changed."""
    changed = "c" * 64

    def fill(old: OldCatalog) -> None:
        old.add(FIRST)
        now = old.add(SECOND)
        old.add(THIRD, missing=True)
        former = [
            (old_id(HASH, "Before/Boat.png"), now),
            (old_id(changed, SECOND), now),
            (old_id(changed, "Before/Boat.png"), now),
        ]
        old.connection.executemany("INSERT INTO former_ids VALUES (?, ?)", former)

    client = upgraded(fill)

    for path in (FIRST, SECOND, THIRD, "Before/Boat.png"):
        assert stored_work(client, old_id(HASH, path))["id"] == WORK
    for older in (
        old_id(HASH, SECOND),
        old_id(changed, SECOND),
        old_id(changed, "Before/Boat.png"),
    ):
        place = client.get("/api/art/position", params={"id": older}).json()
        assert (place["id"], place["position"]) == (WORK, 0)
