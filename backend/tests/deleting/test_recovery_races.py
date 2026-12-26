"""Filesystem and catalog recovery for artwork deletion."""

from __future__ import annotations

import hashlib

import pytest

from artwall.core.config import Settings
from artwall.deleting import filesystem as deletion_filesystem
from artwall.deleting.filesystem import DeletionFiles, DeletionRecoveryError
from support.deleting import catalog_with_records, make_deleter


def test_verify_rejects_changed_staged_content(settings: Settings) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    files = DeletionFiles(settings.art_root, settings.data_dir)
    deletion = files.stage([image], artwork_id="sha256:test")
    deletion.files[0].staged.write_bytes(b"changed after staging")

    with pytest.raises(DeletionRecoveryError):
        files.verify(deletion)


def test_staging_failure_preserves_a_replacement(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = settings.art_root / "Albums" / "Sunset_One.jpg"
    second = settings.art_root / "Albums" / "Dawn.jpg"
    files = DeletionFiles(settings.art_root, settings.data_dir)
    real_replace = deletion_filesystem.os.replace
    calls = 0

    def replace(source: object, target: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            real_replace(source, target)
            first.write_bytes(b"replacement at first path")
            return
        if calls == 2:
            raise OSError("injected second rename failure")
        real_replace(source, target)

    monkeypatch.setattr(deletion_filesystem.os, "replace", replace)
    with pytest.raises(DeletionRecoveryError):
        files.stage([first, second], artwork_id="sha256:test")

    assert first.read_bytes() == b"replacement at first path"
    assert list((settings.data_dir / "files-being-deleted").glob("*.json"))


def test_stage_rejects_content_changed_since_confirmation(
    settings: Settings,
) -> None:
    image = settings.art_root / "Albums" / "Sunset_One.jpg"
    expected_hash = hashlib.sha256(image.read_bytes()).hexdigest()
    image.write_bytes(b"changed after confirmation")
    files = DeletionFiles(settings.art_root, settings.data_dir)

    with pytest.raises(DeletionRecoveryError):
        files.stage(
            [image],
            artwork_id="sha256:test",
            sha256=expected_hash,
            expected_hashes={image: expected_hash},
        )

    assert image.read_bytes() == b"changed after confirmation"


def test_recover_keeps_journal_while_the_art_root_is_unavailable(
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
    away = settings.art_root.with_name("art-away")
    settings.art_root.rename(away)

    deleter.recover()

    assert deletion.journal.exists()
    away.rename(settings.art_root)
    deleter.recover()
    assert image.exists()
    assert sidecar.exists()
    assert not deletion.journal.exists()
