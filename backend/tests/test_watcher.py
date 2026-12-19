"""Filesystem event filtering tests for artwork watching."""

from __future__ import annotations

from pathlib import Path

import pytest
from watchdog.events import (
    DirCreatedEvent,
    DirDeletedEvent,
    DirMovedEvent,
    FileModifiedEvent,
)

from artwall.watcher import ImageChangeHandler
from conftest import make_image


def test_sidecar_only_directory_events_do_not_notify(tmp_path: Path) -> None:
    """Creating or removing a metadata-only directory starts no scan."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    directory = art_root / "metadata"
    directory.mkdir()
    (directory / "artwork.json").write_text("{}", encoding="utf-8")
    changes: list[str] = []
    handler = ImageChangeHandler(art_root, lambda: changes.append("change"))

    handler.on_any_event(DirCreatedEvent(str(directory)))
    handler.on_any_event(DirDeletedEvent(str(directory)))

    assert changes == []


def test_sidecar_file_events_do_not_notify(tmp_path: Path) -> None:
    """JSON sidecar changes are not artwork catalog changes."""
    root = tmp_path / "art"
    root.mkdir()
    changes: list[str] = []
    handler = ImageChangeHandler(root, lambda: changes.append("change"))

    handler.on_any_event(FileModifiedEvent(str(root / "Artwork.json")))

    assert changes == []


def test_directory_containing_supported_image_notifies(tmp_path: Path) -> None:
    """A newly created directory with artwork remains a relevant change."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    directory = art_root / "new-album"
    directory.mkdir()
    make_image(directory / "One.png", (10, 20, 30))
    changes: list[str] = []
    handler = ImageChangeHandler(art_root, lambda: changes.append("change"))

    handler.on_any_event(DirCreatedEvent(str(directory)))

    assert len(changes) == 1


def test_move_out_of_image_directory_notifies(tmp_path: Path) -> None:
    """Moving a populated directory out of the root invalidates its catalog."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    source = art_root / "album"
    source.mkdir()
    make_image(source / "One.png", (10, 20, 30))
    outside = tmp_path / "outside"
    outside.mkdir()
    changes: list[str] = []
    handler = ImageChangeHandler(art_root, lambda: changes.append("change"))
    source.rename(outside / "album")

    handler.on_any_event(DirMovedEvent(str(source), str(outside / "album")))

    assert len(changes) == 1


def test_directory_read_errors_are_visible(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Directory traversal failures are not silently treated as empty folders."""
    art_root = tmp_path / "art"
    art_root.mkdir()
    directory = art_root / "album"
    directory.mkdir()
    handler = ImageChangeHandler(art_root, lambda: None)

    def fail_walk(path: Path, onerror) -> None:
        onerror(OSError("directory denied"))

    monkeypatch.setattr("artwall.watcher.os.walk", fail_walk)
    with pytest.raises(OSError, match="directory denied"):
        handler.on_any_event(DirCreatedEvent(str(directory)))
