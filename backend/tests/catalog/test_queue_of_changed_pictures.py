"""How the Curator's queue follows works whose pictures change."""

from __future__ import annotations

from pathlib import Path

from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.catalog.curation import Curation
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


def _paths(catalog: Catalog, works: list[Queued]) -> list[str]:
    found = [catalog.get(work.artwork_id) for work in works]
    return [record.relative_path for record in found if record is not None]


def test_a_work_without_a_match_waits_again_when_its_picture_changes(
    tmp_path: Path,
) -> None:
    """The Curator may have seen a picture that was not all there yet."""
    catalog = _catalog(tmp_path, "A/1.png", "A/2.png")
    catalog.queue.start_run()
    works = catalog.queue.take(2)
    for work in works * 3:
        catalog.queue.failed(work.artwork_id, told("gave-up-after-errors"))
    assert catalog.queue.take(2) == []

    catalog.replace_all([_record("A/1.png", "f" * 64), _record("A/2.png")])

    [again] = catalog.queue.take(2)
    assert _paths(catalog, [again]) == ["A/1.png"]
    assert again.tries == 0


def test_a_waiting_work_gets_new_tries_when_its_picture_changes(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png")
    catalog.queue.start_run()
    [work] = catalog.queue.take(1)
    catalog.queue.failed(work.artwork_id, told("gave-up-after-errors"))

    catalog.replace_all([_record("A/1.png", "f" * 64)])

    assert [work.tries for work in catalog.queue.take(1)] == [0]


def test_a_curated_work_does_not_wait_again_when_its_picture_changes(
    tmp_path: Path,
) -> None:
    catalog = _catalog(tmp_path, "A/1.png")
    catalog.queue.start_run()
    [work] = catalog.queue.take(1)
    catalog.save_curation(work.artwork_id, Curation(status="curated", notes="Found."))

    catalog.replace_all([_record("A/1.png", "f" * 64)])

    assert catalog.queue.take(1) == []


def test_copies_without_a_match_wait_again_when_each_becomes_another_picture(
    tmp_path: Path,
) -> None:
    """Stalled copies can all be empty, and so one work."""
    names = ("A/1.png", "A/2.png", "A/3.png")
    catalog = _catalog(tmp_path)
    catalog.replace_all([_record(name, "e" * 64) for name in names])
    catalog.queue.start_run()
    [work] = catalog.queue.take(3)
    for _ in range(3):
        catalog.queue.failed(work.artwork_id, told("gave-up-after-errors"))

    catalog.replace_all([_record(name) for name in names])

    assert _paths(catalog, catalog.queue.take(5)) == list(names)


def test_a_work_whose_picture_changed_under_the_curator_waits_again(
    tmp_path: Path,
) -> None:
    """No match for the earlier picture says nothing about the new one."""
    catalog = _catalog(tmp_path, "A/1.png")
    catalog.queue.start_run()
    [work] = catalog.queue.take(1)
    catalog.replace_all([_record("A/1.png", "f" * 64)])

    nothing = Curation(status="unable-to-match", notes="Damaged.")
    catalog.save_curation(work.artwork_id, nothing)
    [again] = catalog.queue.take(1)
    assert _paths(catalog, [again]) == ["A/1.png"]

    catalog.save_curation(again.artwork_id, nothing)
    assert catalog.queue.take(1) == []
