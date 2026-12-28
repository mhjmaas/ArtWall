"""The Curator's queue in the catalog: what waits, in which order, and how it
follows scans, marks, and edits."""

from __future__ import annotations

import time
from pathlib import Path

from artwall.artworks.origins import Origins
from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.curation import Curation
from artwall.catalog.edit import ArtworkEdit
from artwall.catalog.queue.entries import Queued
from artwall.catalog.store import Catalog
from artwall.core.codes import told


def _record(relative_path: str, sha256: str | None = None) -> ArtworkRecord:
    sha256 = sha256 or relative_path.encode().hex().ljust(64, "0")[:64]
    return ArtworkRecord(
        id=make_artwork_id(sha256),
        sha256=sha256,
        relative_path=relative_path,
        title=relative_path.rpartition("/")[2],
        artist=None,
        year=None,
        width=10,
        height=20,
        orientation=None,
        format="PNG",
        file_size=1,
        modified_at=0,
    )


def _catalog(tmp_path: Path, *paths: str, art: str = "") -> Catalog:
    """A catalog of these files, whose folder art holds art."""
    catalog = Catalog(tmp_path)
    catalog.replace_all([_record(path) for path in paths])
    catalog.folder_marks.mark(art, "art")
    return catalog


def _id(catalog: Catalog, relative_path: str) -> str:
    with catalog.connect() as connection:
        row = connection.execute(
            "SELECT id FROM artworks WHERE relative_path = ?", (relative_path,)
        ).fetchone()
    return str(row[0])


def _paths(catalog: Catalog, works: list[Queued]) -> list[str]:
    found = [catalog.get(work.artwork_id) for work in works]
    return [record.relative_path for record in found if record is not None]


def test_the_first_run_queues_all_art_folder_by_folder_in_the_order_of_the_wall(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "B/2.png", "A/10.png", "B/1.png", "A/9.png")

    assert catalog.queue.start_run() == 4

    taken = catalog.queue.take(10)
    assert _paths(catalog, taken) == ["A/9.png", "A/10.png", "B/1.png", "B/2.png"]
    assert {catalog.get(w.artwork_id).curation_status for w in taken} == {"waiting"}


def test_a_busy_work_is_not_taken_again(tmp_path: Path) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "A/3.png")
    catalog.queue.start_run()

    first = catalog.queue.take(2)
    second = catalog.queue.take(2)

    assert _paths(catalog, first) == ["A/1.png", "A/2.png"]
    assert _paths(catalog, second) == ["A/3.png"]


def test_works_to_curate_again_go_first_in_the_order_they_were_asked_for(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "B/1.png", "B/2.png")
    catalog.queue.start_run()
    ids = {path: _id(catalog, path) for path in ("B/2.png", "A/2.png")}

    catalog.queue.add([ids["B/2.png"]], "first")
    catalog.queue.add([ids["A/2.png"]], "first")

    taken = catalog.queue.take(4)
    assert _paths(catalog, taken) == ["B/2.png", "A/2.png", "A/1.png", "B/1.png"]


def test_curating_a_work_again_queues_it_even_before_the_first_run(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    artwork_id = _id(catalog, "A/2.png")

    assert catalog.queue.add([artwork_id], "first") == 1

    assert [work.artwork_id for work in catalog.queue.take(4)] == [artwork_id]
    assert catalog.get(artwork_id).curation_status == "waiting"
    assert catalog.get(_id(catalog, "A/1.png")).curation_status == "not-curated"


def test_chosen_works_go_after_those_to_curate_again_and_wait_only_once(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "B/1.png", "B/2.png")
    ids = [_id(catalog, path) for path in ("B/1.png", "B/2.png", "A/2.png")]

    catalog.queue.add(ids[:2], "chosen", Choices(frozenset({"style"})))
    catalog.queue.add(ids[1:2], "chosen", Choices(frozenset({"tags"})))
    catalog.queue.add(ids[2:], "first")

    taken = catalog.queue.take(10)
    assert _paths(catalog, taken) == ["A/2.png", "B/1.png", "B/2.png"]
    assert [work.choices for work in taken] == [
        EVERYTHING,
        Choices(frozenset({"style"})),
        Choices(frozenset({"style", "tags"})),
    ]


def test_a_work_that_waits_for_everything_keeps_waiting_for_everything(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png")
    catalog.queue.start_run()

    catalog.queue.add(
        [_id(catalog, "A/1.png")], "chosen", Choices(frozenset({"style"}))
    )

    [work] = catalog.queue.take(10)
    assert work.choices == EVERYTHING


def test_a_work_that_fails_three_times_is_unable_to_match_with_the_reason(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.start_run()
    reason = told("gave-up-after-time")

    for tries in range(3):
        [work, _] = catalog.queue.take(2)
        assert work.tries == tries
        gave_up = catalog.queue.failed(work.artwork_id, reason)
        catalog.queue.release(_.artwork_id)
        assert gave_up == (tries == 2)

    record = catalog.get(work.artwork_id)
    assert record.curation_status == "unable-to-match"
    assert record.curators_notes is None
    assert record.artwalls_notes == (reason,)
    assert _paths(catalog, catalog.queue.take(2)) == ["A/2.png"]


def test_saving_what_the_curator_found_takes_the_work_out_of_the_queue(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.start_run()
    [work] = catalog.queue.take(1)

    catalog.save_curation(work.artwork_id, Curation("curated", "Found it."))
    catalog.queue.release_all()

    assert _paths(catalog, catalog.queue.take(5)) == ["A/2.png"]


def test_after_a_restart_busy_works_wait_again_and_nothing_is_lost(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "A/3.png")
    catalog.queue.start_run()
    catalog.queue.take(2)

    restarted = Catalog(tmp_path)
    restarted.queue.release_all()

    taken = restarted.queue.take(5)
    assert _paths(restarted, taken) == ["A/1.png", "A/2.png", "A/3.png"]


def test_saves_of_the_queue_reach_the_wall_once_they_are_published(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.start_run()
    before = catalog.last_commit().snapshot

    for work in catalog.queue.take(2):
        curation = Curation("curated", "Found it.")
        catalog.save_curation(work.artwork_id, curation, publish=False)
    assert catalog.last_commit().snapshot == before

    catalog.publish()
    assert catalog.last_commit().snapshot == before + 1


def test_a_renamed_or_moved_work_keeps_its_place_and_its_tries(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "A/3.png")
    catalog.queue.add([_id(catalog, "A/3.png")], "first")
    [work] = catalog.queue.take(1)
    catalog.queue.failed(work.artwork_id, "Too long.")
    catalog.queue.start_run()

    catalog.replace_all(
        [
            _record("A/1.png"),
            _record("A/2.png"),
            _record("A/Moved here.png", _record("A/3.png").sha256),
        ]
    )

    [first, *rest] = catalog.queue.take(5)
    assert _paths(catalog, [first, *rest]) == ["A/Moved here.png", "A/1.png", "A/2.png"]
    assert first.tries == 1


def test_deleted_art_leaves_the_queue(tmp_path: Path) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.start_run()

    catalog.replace_all([_record("A/2.png")])

    assert _paths(catalog, catalog.queue.take(5)) == ["A/2.png"]


def test_missing_art_gets_its_earlier_status_and_waits_again_if_it_is_not_curated(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "A/3.png")
    again = _id(catalog, "A/2.png")
    catalog.save_curation(again, Curation("curated", "Found."))
    catalog.queue.start_run()
    catalog.queue.add([again], "first")
    assert catalog.queue.progress().waiting == 3

    catalog.replace_all([_record("A/3.png")])
    progress = catalog.queue.progress()
    assert (progress.waiting, progress.of, progress.more) == (1, 1, 0)
    # The Curator may have been busy with it, and saves nothing then.
    assert catalog.save_curation(again, Curation("unable-to-match", "Late.")) is None

    catalog.replace_all([_record(f"A/{number}.png") for number in (1, 2, 3)])

    assert _paths(catalog, catalog.queue.take(5)) == ["A/1.png", "A/3.png"]
    returned = catalog.get(again)
    assert (returned.curation_status, returned.curators_notes) == ("curated", "Found.")


def test_missing_art_waits_for_nothing_before_the_first_run(tmp_path: Path) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.add([_id(catalog, "A/1.png")], "chosen")

    catalog.replace_all([_record("A/2.png")])
    catalog.replace_all([_record("A/1.png"), _record("A/2.png")])

    assert catalog.queue.take(5) == []
    assert catalog.get(_id(catalog, "A/1.png")).curation_status == "not-curated"


def test_new_art_joins_the_queue_once_the_first_run_has_started(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png")
    catalog.replace_all([_record("A/1.png"), _record("A/2.png")])
    assert catalog.queue.take(5) == []

    catalog.queue.start_run()
    catalog.queue.take(5)
    catalog.replace_all([_record(p) for p in ("A/1.png", "A/2.png", "A/3.png")])

    assert _paths(catalog, catalog.queue.take(5)) == ["A/3.png"]
    assert catalog.get(_id(catalog, "A/3.png")).curation_status == "waiting"


def test_works_of_a_folder_that_is_no_art_any_more_leave_and_are_not_curated(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "B/1.png")
    catalog.queue.start_run()

    catalog.folder_marks.mark("B", "ai-image")

    assert _paths(catalog, catalog.queue.take(5)) == ["A/1.png"]
    assert catalog.get(_id(catalog, "B/1.png")).curation_status == "not-curated"


def test_works_marked_as_art_later_wait_until_the_user_adds_them(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "B/1.png", "B/2.png", art="A")
    catalog.queue.start_run()
    catalog.queue.take(5)

    catalog.folder_marks.mark("B", "art")
    assert catalog.queue.take(5) == []
    assert catalog.queue.progress().more == 2

    assert catalog.queue.add_more() == 2
    assert _paths(catalog, catalog.queue.take(5)) == ["B/1.png", "B/2.png"]
    assert catalog.queue.progress().more == 0


def test_a_waiting_work_that_the_user_checks_leaves_the_queue(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.start_run()

    catalog.save_edit(_id(catalog, "A/1.png"), ArtworkEdit({"year": 1900}, Origins()))

    assert _paths(catalog, catalog.queue.take(5)) == ["A/2.png"]


def test_a_pause_is_kept_across_restarts(tmp_path: Path) -> None:
    catalog = _catalog(tmp_path, "A/1.png")

    catalog.queue.set_paused(True)
    assert Catalog(tmp_path).queue.progress().paused

    catalog.queue.set_paused(False)
    assert not Catalog(tmp_path).queue.progress().paused


def test_a_queue_of_80000_works_keeps_its_order_and_count_quickly(
    tmp_path: Path,
) -> None:
    paths = [f"Folder {f}/{n}.png" for f in range(400, 0, -1) for n in range(200)]
    catalog = _catalog(tmp_path, *paths)
    last = _id(catalog, "Folder 400/199.png")

    started = time.monotonic()
    assert catalog.queue.start_run() == 80_000
    catalog.queue.add([last], "first")
    taken = catalog.queue.take(4)
    progress = catalog.queue.progress()
    seconds = time.monotonic() - started

    assert _paths(catalog, taken) == [
        "Folder 400/199.png",
        "Folder 1/0.png",
        "Folder 1/1.png",
        "Folder 1/2.png",
    ]
    assert (progress.waiting, progress.done, progress.of) == (80_000, 0, 80_000)
    assert seconds < 3, seconds
    timed = time.monotonic()
    catalog.queue.take(4)
    assert time.monotonic() - timed < 0.3


def test_curating_again_starts_the_tries_over_and_new_art_keeps_the_wall_order(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "B/1.png")
    catalog.queue.start_run()
    [work, _] = catalog.queue.take(2)
    catalog.queue.failed(work.artwork_id, "Too long.")
    catalog.queue.release_all()
    catalog.replace_all([_record(p) for p in ("A/1.png", "A/2.png", "B/1.png")])

    catalog.queue.add([work.artwork_id], "first")
    catalog.queue.add_more()

    taken = catalog.queue.take(5)
    assert _paths(catalog, taken) == ["A/1.png", "A/2.png", "B/1.png"]
    assert taken[0].tries == 0


def test_a_few_works_are_taken_from_each_folder_in_turn_and_only_they_wait(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png", "A/3.png", "B/1.png", "C/1.png")
    curated = _id(catalog, "C/1.png")
    catalog.queue.add([curated], "chosen")
    catalog.queue.take(1)
    catalog.queue.failed(curated, "No.")
    catalog.queue.failed(curated, "No.")
    catalog.queue.failed(curated, "No.")

    tried = catalog.queue.add_from_each_folder(4)

    assert tried == [
        _id(catalog, path) for path in ("A/1.png", "B/1.png", "A/2.png", "A/3.png")
    ]
    waiting = [work.artwork_id for work in catalog.queue.take(10)]
    assert sorted(waiting) == sorted(tried)
