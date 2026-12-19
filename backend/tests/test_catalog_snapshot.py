"""Catalog snapshot merge behavior at the backend module seam."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from artwall.catalog import Catalog
from artwall.catalog_snapshot import merge_records
from artwall.scanner import ArtworkRecord, make_artwork_id, scan_art_root


def _record(relative_path: str, title: str, sha256: str = "a" * 64) -> ArtworkRecord:
    return ArtworkRecord(
        id=make_artwork_id(sha256, relative_path),
        sha256=sha256,
        relative_path=relative_path,
        title=title,
        artist=None,
        year=None,
        width=10,
        height=20,
        orientation=None,
        format="PNG",
        file_size=1,
        modified_at=0,
    )


def test_merge_preserves_metadata_for_an_unambiguous_rename() -> None:
    """A one-to-one content match carries curated fields across a rename."""
    previous = [_record("Albums/Old.png", "Curated title")]
    scanned = [_record("Albums/New.png", "New fallback")]

    merged = merge_records(previous, scanned)

    assert len(merged) == 1
    assert merged[0].relative_path == "Albums/New.png"
    assert merged[0].title == "Curated title"


def test_merge_does_not_guess_between_ambiguous_duplicate_content() -> None:
    """Ambiguous duplicate groups remain new instead of sharing metadata."""
    sha256 = "b" * 64
    previous = [
        _record("Albums/A.png", "A title", sha256),
        _record("Albums/B.png", "B title", sha256),
    ]
    scanned = [
        _record("Albums/C.png", "C fallback", sha256),
        _record("Albums/D.png", "D fallback", sha256),
    ]

    merged = merge_records(previous, scanned)

    assert [record.title for record in merged] == [
        "C fallback",
        "D fallback",
    ]


def test_merge_matches_rename_after_exact_duplicate_path_match() -> None:
    """An exact path match leaves one unambiguous rename candidate."""
    sha256 = "c" * 64
    previous = [
        _record("Albums/A.png", "A title", sha256),
        _record("Albums/B.png", "B title", sha256),
    ]
    scanned = [
        _record("Albums/A.png", "A fallback", sha256),
        _record("Albums/C.png", "C fallback", sha256),
    ]

    merged = merge_records(previous, scanned)

    assert [record.title for record in merged] == ["A title", "B title"]


def test_scan_requires_matcher_callbacks_together(tmp_path: Path) -> None:
    """Catalog-backed matching requires both the plan and record loader."""
    with pytest.raises(ValueError, match="provided together"):
        scan_art_root(tmp_path, match_plan=lambda records: [])
    with pytest.raises(ValueError, match="provided together"):
        scan_art_root(tmp_path, load_record=lambda artwork_id: None)


def test_staging_failure_restores_previous_catalog(tmp_path: Path) -> None:
    """A failed staged publication rolls back to the last good snapshot."""
    catalog = Catalog(tmp_path)
    original = _record("Albums/Original.png", "Original", "d" * 64)
    catalog.replace_all([original])
    first = replace(_record("Albums/First.png", "First", "e" * 64), id="duplicate-id")
    second = replace(
        _record("Albums/Second.png", "Second", "f" * 64), id="duplicate-id"
    )

    with pytest.raises(sqlite3.IntegrityError):
        catalog.replace_all([first, second])

    assert catalog.get(original.id) == original
    records, total = catalog.list_page(10, 0)
    assert total == 1
    assert [record.relative_path for record in records] == ["Albums/Original.png"]
