"""Path-safety behavior of the artwork deletion service."""

from __future__ import annotations

import hashlib

import pytest

from artwall.core.config import Settings
from artwall.deleting.service import ArtworkChangedError, DeleteExpectation
from support.deleting import catalog_with_records, make_deleter
from support.files import make_image


def test_an_unrelated_symlink_does_not_block_deletion(settings: Settings) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    other = settings.art_root / "Albums" / "Dawn.jpg"
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    other.unlink()
    other.symlink_to(settings.art_root / "notes.txt")
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert not image.exists()
    assert other.is_symlink()
    assert catalog.get(record.id) is None


def test_a_symlinked_target_is_refused_cleanly(settings: Settings) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    other = settings.art_root / "Albums" / "Dawn.jpg"
    expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    image.unlink()
    image.symlink_to(other)
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
    )

    with pytest.raises(ArtworkChangedError):
        deleter.delete(record.id, expected)

    assert image.is_symlink()
    assert catalog.get(record.id) is not None


def test_delete_keeps_sidecar_shared_with_a_case_variant(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    shared_sidecar = image.with_suffix(".json")
    shared_sidecar.write_text('{"title":"Shared"}', encoding="utf-8")
    other = settings.art_root / "Albums" / "SUNSET_ONE.png"
    make_image(other, (1, 2, 3))
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    other_record = next(
        one for one in records if one.relative_path == "Albums/SUNSET_ONE.png"
    )
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert shared_sidecar.exists()
    assert other.exists()
    assert catalog.get(other_record.id) is not None
