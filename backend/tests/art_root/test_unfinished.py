"""Telling files that are still copied from finished and from damaged ones."""

from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from artwall.art_root import unfinished
from artwall.art_root.scanner import scan_art_root
from artwall.art_root.unfinished import UnfinishedFiles
from artwall.artworks.record import ArtworkRecord
from support.files import make_detailed_jpeg

PICTURE = make_detailed_jpeg()


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "New.jpg"


def read(path: Path) -> ArtworkRecord:
    (record,) = scan_art_root(path.parent)
    return record


def hold_half(files: UnfinishedFiles, path: Path) -> None:
    path.write_bytes(PICTURE[: len(PICTURE) // 2])
    assert files.hold_if_unfinished(path, read(path))


@pytest.mark.parametrize(
    "content",
    [
        b"",
        PICTURE[: len(PICTURE) // 2],
        PICTURE[:-2],
        # As some programs make a file, which gets its content after that.
        PICTURE[: len(PICTURE) // 2].ljust(len(PICTURE), b"\0"),
    ],
    ids=["empty", "half", "almost whole", "with zeros at the end"],
)
def test_a_part_of_a_picture_is_held_until_all_is_there(
    path: Path, content: bytes
) -> None:
    files = UnfinishedFiles()
    path.write_bytes(content)
    assert files.hold_if_unfinished(path, read(path))
    assert [file.relative_path for file, _ in files.files()] == ["New.jpg"]

    path.write_bytes(PICTURE)
    assert not files.hold_if_unfinished(path, read(path))
    assert files.files() == []


def test_a_file_that_changed_since_it_was_read_is_held(path: Path) -> None:
    path.write_bytes(PICTURE)
    record = read(path)
    path.write_bytes(PICTURE + b"more")
    assert UnfinishedFiles().hold_if_unfinished(path, record)


def test_a_copy_that_keeps_its_old_time_is_held_too(path: Path) -> None:
    path.write_bytes(PICTURE[:-100])
    os.utime(path, (1, 1))
    assert UnfinishedFiles().hold_if_unfinished(path, read(path))


def test_a_damaged_file_from_long_ago_is_not_held(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path.write_bytes(PICTURE[:-100])
    record = read(path)
    in_two_hours = time.time() + 7200
    monkeypatch.setattr(unfinished.time, "time", lambda: in_two_hours)
    assert not UnfinishedFiles().hold_if_unfinished(path, record)


def test_a_file_needs_a_scan_once_it_stops_changing(path: Path) -> None:
    files = UnfinishedFiles()
    hold_half(files, path)
    assert files.take_due(0) == []

    path.write_bytes(PICTURE)
    assert files.take_due(0) == []  # It may still be growing.
    assert files.take_due(60) == []
    assert files.take_due(0) == [path]
    assert files.take_due(0) == []


def test_a_file_that_is_gone_is_forgotten(path: Path) -> None:
    files = UnfinishedFiles()
    hold_half(files, path)
    path.unlink()
    assert files.take_due(0) == [path]
    assert files.take_due(0) == []
    assert files.files() == []


def test_a_file_that_stays_the_same_is_given_up_on(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = UnfinishedFiles()
    hold_half(files, path)
    monkeypatch.setattr(unfinished, "GIVE_UP_AFTER_SECONDS", 0)
    assert files.take_due(0) == [path]
    assert files.take_due(0) == []
    assert files.files() == []
    assert not files.hold_if_unfinished(path, read(path))

    path.write_bytes(PICTURE[:-100])
    assert files.hold_if_unfinished(path, read(path))


def test_a_file_that_a_scan_did_not_meet_is_forgotten(path: Path) -> None:
    """As when only the letter case of its name changed, so that it still answers."""
    files = UnfinishedFiles()
    hold_half(files, path)
    files.keep_only({"New.jpg"})
    assert len(files.files()) == 1
    files.keep_only({"new.jpg"})
    assert files.files() == []


def test_a_share_that_hangs_keeps_nobody_else_waiting(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The status of scans asks for the files while it is looked at them."""
    files = UnfinishedFiles()
    hold_half(files, path)
    looking, release = threading.Event(), threading.Event()

    def hang(path: Path, relative_path: str) -> None:
        looking.set()
        assert release.wait(5)

    monkeypatch.setattr(unfinished, "_file_at", hang)
    with ThreadPoolExecutor() as executor:
        due = executor.submit(files.take_due, 0)
        try:
            assert looking.wait(5)
            assert len(executor.submit(files.files).result(timeout=2)) == 1
        finally:
            release.set()
        assert due.result(timeout=5) == [path]
