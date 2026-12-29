"""Catalog snapshot merge behavior at the backend module seam."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from artwall.artworks.origins import Origin, Origins
from artwall.artworks.record import ArtworkRecord, CurationStatus, make_artwork_id
from artwall.artworks.work_texts import showing_in
from artwall.catalog.saving.edit import ArtworkEdit
from artwall.catalog.store import Catalog


def _record(relative_path: str, title: str, sha256: str = "a" * 64) -> ArtworkRecord:
    return ArtworkRecord(
        id=make_artwork_id(sha256),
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


def _without_places(catalog: Catalog, artwork_id: str) -> ArtworkRecord:
    found = catalog.get(artwork_id)
    assert found is not None
    return replace(found, places=())


def _titles_after_replacing(
    data_dir: Path, previous: list[ArtworkRecord], scanned: list[ArtworkRecord]
) -> list[str]:
    catalog = Catalog(data_dir)
    catalog.replace_all(previous)
    catalog.replace_all(scanned)
    page = catalog.snapshot_page(10, 0)
    assert [record.relative_path for record in page.records] == [
        record.relative_path for record in scanned
    ]
    return [record.title for record in page.records]


def test_merge_preserves_metadata_for_an_unambiguous_rename(tmp_path: Path) -> None:
    """A one-to-one content match carries curated fields across a rename."""
    previous = [_record("Albums/Old.png", "Curated title")]
    scanned = [_record("Albums/New.png", "New fallback")]

    assert _titles_after_replacing(tmp_path, previous, scanned) == ["Curated title"]


@pytest.mark.parametrize("now", [("C", "D"), ("A", "C"), ("B", "C"), ("D",)])
def test_identical_files_are_one_artwork_that_keeps_its_metadata(
    tmp_path: Path, now: tuple[str, ...]
) -> None:
    """Whichever of its files moved or are gone."""
    catalog = Catalog(tmp_path)
    catalog.replace_all(
        [_record("Albums/A.png", "A title"), _record("Albums/B.png", "B title")]
    )

    catalog.replace_all([_record(f"Albums/{name}.png", "Fallback") for name in now])

    [found] = catalog.snapshot_page(10, 0).records
    assert (found.title, found.relative_path) == ("A title", f"Albums/{now[0]}.png")


@pytest.mark.parametrize(
    "status",
    ["not-curated", "waiting", "curated", "unable-to-match", "checked-by-you"],
)
def test_merge_keeps_what_the_curator_stores(
    tmp_path: Path, status: CurationStatus
) -> None:
    """Notes, status, origins, and removed names follow a renamed file."""
    described = replace(
        _record("Albums/Old.png", "Boats"),
        style="Impressionism",
        # Art, as only art waits for the Curator.
        kind="art",
        curation_status=status,
        curators_notes="The file name has the title.\nThe picture matches.",
        tags=("sea",),
        origins=Origins(
            fields={
                "title": Origin("source", "Museum of Boats", "https://a.example"),
                # Chosen, because otherwise it is what its folder gives.
                "kind": Origin("user"),
            },
            tags={"sea": Origin("curator")},
        ),
        removed_tags=("paint",),
        removed_collections=("Harbors",),
    )
    # With its texts by language, as the catalog returns it.
    stored = showing_in(described, "en")
    scanned = replace(_record("Albums/New.png", "New fallback"), file_size=2)
    catalog = Catalog(tmp_path)
    catalog.replace_all([described])
    assert _without_places(catalog, stored.id) == stored

    catalog.replace_all([scanned])

    assert _without_places(catalog, scanned.id) == replace(
        stored, relative_path=scanned.relative_path, file_size=2
    )


def test_staging_failure_restores_previous_catalog(tmp_path: Path) -> None:
    """A failed staged publication rolls back to the last good snapshot."""
    catalog = Catalog(tmp_path)
    original = _record("Albums/Original.png", "Original", "d" * 64)
    catalog.replace_all([original])
    first = _record("Albums/First.png", "First", "e" * 64)
    # The catalog refuses a file without a size.
    second = replace(
        _record("Albums/Second.png", "Second", "f" * 64), file_size=cast(int, None)
    )

    with pytest.raises(sqlite3.IntegrityError):
        catalog.replace_all([first, second])

    assert _without_places(catalog, original.id) == showing_in(original, "en")
    page = catalog.snapshot_page(10, 0)
    assert page.total == 1
    assert [record.relative_path for record in page.records] == ["Albums/Original.png"]


def test_collections_that_only_differ_in_letter_case_or_spaces_are_one(
    tmp_path: Path,
) -> None:
    """Sidecars can name them so, and the catalog keeps the first spelling."""
    catalog = Catalog(tmp_path)
    names = ("Boats", "boats", "Old  Harbors")
    record = replace(_record("Albums/A.png", "A"), collections=names)
    catalog.replace_all([record])

    saved = catalog.save_edit(record.id, ArtworkEdit({"collections": (*names, "New")}))

    assert saved is not None
    edited = saved.record
    assert edited == catalog.get(record.id)
    assert edited.collections == ("Boats", "Old Harbors", "New")
    assert edited.removed_collections == ()
    assert edited.origins.collections == {"New": Origin("user")}
