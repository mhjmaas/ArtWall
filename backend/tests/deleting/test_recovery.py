"""Filesystem and catalog recovery for artwork deletion."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

import pytest

from artwall.art_root.scanner import scan_art_root
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.files.removing import CatalogRemover
from artwall.catalog.store import Catalog
from artwall.core.config import Settings
from artwall.deleting.filesystem import DeletionFiles, DeletionRecoveryError
from artwall.deleting.service import ArtworkDeleter, DeleteExpectation
from artwall.scanning.lifecycle import ScanManager
from support.deleting import catalog_with_records, make_deleter


def test_recover_restores_staged_files_when_the_catalog_delete_did_not_commit(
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
    files = DeletionFiles(settings.art_root, settings.data_dir)

    files.stage([image, sidecar], artwork_id=record.id)
    assert not image.exists()
    assert not sidecar.exists()

    deleter.recover()

    assert image.exists()
    assert sidecar.exists()
    assert catalog.get(record.id) is not None
    assert list((settings.data_dir / "files-being-deleted").glob("*.json")) == []


def test_recover_preserves_a_file_recreated_while_staged(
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
    files = DeletionFiles(settings.art_root, settings.data_dir)
    deletion = files.stage([image, sidecar], artwork_id=record.id)
    image.write_bytes(b"a replacement made after staging")

    with pytest.raises(DeletionRecoveryError):
        deleter.recover()

    assert image.read_bytes() == b"a replacement made after staging"
    assert deletion.files[0].staged.exists()
    assert deletion.journal.exists()
    assert catalog.get(record.id) is not None


def test_recover_finishes_staged_files_after_the_catalog_commit(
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
    files = DeletionFiles(settings.art_root, settings.data_dir)
    expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()
    deletion = files.stage([image, sidecar], artwork_id=record.id)
    removed = CatalogRemover(settings.data_dir).delete(
        record.id,
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
        operation_id=deletion.journal.stem,
    )
    assert removed is not None

    deleter.recover()

    assert not deletion.files[0].staged.exists()
    assert not deletion.files[1].staged.exists()
    assert not deletion.journal.exists()
    assert catalog.get(record.id) is None


def test_rollback_preserves_a_replacement_made_during_delete(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    records = scan_art_root(settings.art_root)

    class ChangingRemover(CatalogRemover):
        def delete(self, artwork_id: str, **kwargs: object) -> None:
            image.write_bytes(b"replacement made during deletion")

    catalog = Catalog(settings.data_dir)
    catalog.replace_all(records)
    remover = ChangingRemover(settings.data_dir)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    manager = ScanManager(settings, catalog)
    deleter = ArtworkDeleter(
        settings.art_root, settings.data_dir, catalog, manager, remover=remover
    )
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )

    with pytest.raises(DeletionRecoveryError):
        deleter.delete(record.id, expected)

    assert image.read_bytes() == b"replacement made during deletion"
    assert list((settings.data_dir / "files-being-deleted").glob("*.json"))
    assert catalog.get(record.id) is not None


def test_finish_preserves_a_replacement_made_after_the_commit(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    records = scan_art_root(settings.art_root)

    class ReplacingRemover(CatalogRemover):
        def delete(
            self,
            artwork_id: str,
            *,
            sha256: str,
            places: Sequence[str],
            operation_id: str,
        ) -> ArtworkRecord | None:
            record = super().delete(
                artwork_id,
                sha256=sha256,
                places=places,
                operation_id=operation_id,
            )
            image.write_bytes(b"replacement made after commit")
            return record

    catalog = Catalog(settings.data_dir)
    catalog.replace_all(records)
    remover = ReplacingRemover(settings.data_dir)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    manager = ScanManager(settings, catalog)
    deleter = ArtworkDeleter(
        settings.art_root, settings.data_dir, catalog, manager, remover=remover
    )
    expected = DeleteExpectation(
        sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
        places=("Albums/Sunset_One.jpg",),
    )

    deleter.delete(record.id, expected)

    assert image.read_bytes() == b"replacement made after commit"
    assert list((settings.data_dir / "files-being-deleted").glob("*.json")) == []
    assert catalog.get(record.id) is None


def test_recover_finishes_after_commit_even_if_an_identical_file_returns(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    sidecar = image.with_suffix(".json")
    sidecar.write_text('{"title":"Mine"}', encoding="utf-8")
    content = image.read_bytes()
    expected_hash = hashlib.sha256(content).hexdigest()
    catalog, records = catalog_with_records(settings)
    record = next(
        one for one in records if one.relative_path == "Albums/Sunset_One.jpg"
    )
    deleter = make_deleter(settings, catalog)
    files = DeletionFiles(settings.art_root, settings.data_dir)
    deletion = files.stage([image, sidecar], artwork_id=record.id, sha256=expected_hash)
    removed = CatalogRemover(settings.data_dir).delete(
        record.id,
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
        operation_id=deletion.journal.stem,
    )
    assert removed is not None
    copy = settings.art_root / "Copies" / "Sunset_One.jpg"
    copy.parent.mkdir()
    copy.write_bytes(content)
    catalog.replace_all(scan_art_root(settings.art_root))
    assert expected_hash in catalog.known_hashes()

    deleter.recover()

    assert not image.exists()
    assert copy.exists()
    assert not deletion.journal.exists()


def test_recover_restores_an_uncommitted_delete_after_start_over(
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
    files = DeletionFiles(settings.art_root, settings.data_dir)
    deletion = files.stage([image, sidecar], artwork_id=record.id)
    catalog.start_over()

    deleter.recover()

    assert image.exists()
    assert sidecar.exists()
    assert not deletion.journal.exists()


def test_recover_finishes_a_committed_delete_after_start_over(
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
    deleter = make_deleter(settings, catalog)
    files = DeletionFiles(settings.art_root, settings.data_dir)
    deletion = files.stage([image, sidecar], artwork_id=record.id)
    removed = CatalogRemover(settings.data_dir).delete(
        record.id,
        sha256=expected_hash,
        places=("Albums/Sunset_One.jpg",),
        operation_id=deletion.journal.stem,
    )
    assert removed is not None
    catalog.start_over()

    deleter.recover()

    assert not image.exists()
    assert not sidecar.exists()
    assert not deletion.journal.exists()
