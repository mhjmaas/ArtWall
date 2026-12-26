"""Behavior of the backend artwork deletion service."""

from __future__ import annotations

import hashlib

import pytest

from artwall.art_root.scanner import scan_art_root
from artwall.core.config import Settings
from artwall.deleting.service import (
    ArtworkChangedError,
    ArtworkNotFoundError,
    DeleteExpectation,
)
from support.deleting import catalog_with_records, make_deleter
from support.files import make_image


def test_delete_removes_the_work_files_sidecar_and_catalog_entry(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert not image.exists()
    assert not sidecar.exists()
    assert catalog.get(record.id) is None
    assert catalog.snapshot_page(100, 0).works == 2


def test_delete_refuses_when_one_place_is_missing(settings: Settings) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    copy = settings.art_root / "Copies" / "Sunset_One.jpg"
    copy.parent.mkdir()
    copy.write_bytes(image.read_bytes())
    copy_sidecar = copy.with_suffix(".json")
    copy_sidecar.write_text('{"title":"Copy"}', encoding="utf-8")
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    copy.unlink()
    catalog.replace_all(scan_art_root(settings.art_root))
    stored = catalog.get(record.id)
    assert stored is not None
    assert {place.missing for place in stored.places} == {False, True}
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg", "Copies/Sunset_One.jpg"),
    )

    with pytest.raises(ArtworkChangedError):
        deleter.delete(record.id, expected)

    assert image.exists()
    assert sidecar.exists()
    assert copy_sidecar.exists()
    assert catalog.get(record.id) is not None


def test_delete_keeps_a_sidecar_still_used_by_another_work(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    shared_sidecar = image.with_suffix(".json")
    shared_sidecar.write_text('{"title":"Shared"}', encoding="utf-8")
    other = settings.art_root / "Albums" / "Sunset_One.png"
    make_image(other, (1, 2, 3))
    copy = settings.art_root / "Copies" / "Sunset_One.jpg"
    copy.parent.mkdir()
    copy.write_bytes(image.read_bytes())
    copy_sidecar = copy.with_suffix(".json")
    copy_sidecar.write_text('{"title":"Copy"}', encoding="utf-8")
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    other_record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.png"
    )
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg", "Copies/Sunset_One.jpg"),
    )

    deleter.delete(record.id, expected)

    assert not image.exists()
    assert not copy.exists()
    assert not copy_sidecar.exists()
    assert shared_sidecar.exists()
    assert other.exists()
    assert catalog.get(record.id) is None
    assert catalog.get(other_record.id) is not None


def test_delete_removes_a_missing_work_and_its_remaining_sidecar(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    image.unlink()
    catalog.replace_all(scan_art_root(settings.art_root))
    assert record.sha256 in catalog.known_hashes()
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert not sidecar.exists()
    assert record.sha256 not in catalog.known_hashes()
    assert catalog.snapshot_page(100, 0).works == 2


def test_delete_an_unknown_work_is_not_found(settings: Settings) -> None:
    catalog, _ = catalog_with_records(settings)
    deleter = make_deleter(settings, catalog)
    artwork_id = f"sha256:{'0' * 64}"
    expected = DeleteExpectation(
        sha256="0" * 64,
        places=("Does/Not/There.jpg",),
    )

    with pytest.raises(ArtworkNotFoundError):
        deleter.delete(artwork_id, expected)


def test_delete_refuses_when_an_identical_file_appears_before_delete(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    content = image.read_bytes()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=hashlib.sha256(content).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )
    copy = settings.art_root / "Copies" / "Sunset_One.jpg"
    copy.parent.mkdir()
    copy.write_bytes(content)

    with pytest.raises(ArtworkChangedError):
        deleter.delete(record.id, expected)

    assert image.exists()
    assert copy.exists()
    assert catalog.get(record.id) is not None

    catalog.replace_all(scan_art_root(settings.art_root))
    expected = DeleteExpectation(
        sha256=hashlib.sha256(content).hexdigest(),
        places=("Albums/Sunset_One.jpg", "Copies/Sunset_One.jpg"),
    )
    deleter.delete(record.id, expected)
    assert not image.exists()
    assert not copy.exists()
    assert catalog.get(record.id) is None


def test_delete_missing_work_refuses_a_late_identical_file(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    content = image.read_bytes()
    expected_hash = hashlib.sha256(content).hexdigest()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    image.unlink()
    catalog.replace_all(scan_art_root(settings.art_root))
    deleter = make_deleter(settings, catalog)
    copy = settings.art_root / "Copies" / "Sunset_One.jpg"
    copy.parent.mkdir()
    copy.write_bytes(content)
    expected = DeleteExpectation(
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
    )

    with pytest.raises(ArtworkChangedError):
        deleter.delete(record.id, expected)

    assert copy.exists()
    assert expected_hash in catalog.known_hashes()


def test_delete_missing_work_keeps_sidecar_of_another_missing_work(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    shared_sidecar = image.with_suffix(".json")
    shared_sidecar.write_text('{"title":"Shared"}', encoding="utf-8")
    other = settings.art_root / "Albums" / "Sunset_One.png"
    make_image(other, (1, 2, 3))
    other_hash = hashlib.sha256(other.read_bytes()).hexdigest()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    image.unlink()
    other.unlink()
    catalog.replace_all(scan_art_root(settings.art_root))
    deleter = make_deleter(settings, catalog)
    expected = DeleteExpectation(
        sha256=record.sha256,
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert shared_sidecar.exists()
    assert other_hash in catalog.known_hashes()


def test_delete_missing_work_with_the_art_root_unavailable(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    image.unlink()
    catalog.replace_all(scan_art_root(settings.art_root))
    deleter = make_deleter(settings, catalog)
    away = settings.art_root.with_name("art-away")
    settings.art_root.rename(away)
    expected = DeleteExpectation(
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert expected_hash not in catalog.known_hashes()
