"""Finding out whether Artwall can write in the art root, which only trying tells."""

from __future__ import annotations

import errno
import os
import shutil
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.adding import writing
from artwall.adding.writing import FileBeingAdded
from artwall.core.config import Settings
from support.client import ClientFactory
from support.files import file_snapshot
from support.pictures_to_add import ADDRESS, hidden_files, take_art_away

not_as_root = pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")


def is_read_only(client: TestClient) -> bool:
    answer = client.get(f"{ADDRESS}/art-folder")
    assert answer.status_code == 200, answer.text
    assert answer.headers["cache-control"] == "no-store"
    told: bool = answer.json()["read_only"]
    return told


@pytest.fixture
def shut(settings: Settings) -> Iterator[Path]:
    """The art root, where nobody may write."""
    settings.art_root.chmod(0o555)
    yield settings.art_root
    settings.art_root.chmod(0o755)


def test_looking_leaves_no_file_and_starts_no_scan(
    client: TestClient, settings: Settings
) -> None:
    files = file_snapshot(settings.art_root)
    before = client.get("/api/scan/status").json()
    assert not is_read_only(client)
    # Longer than it takes to hear of a change, because nothing may follow.
    time.sleep(1)
    assert file_snapshot(settings.art_root) == files
    assert client.get("/api/scan/status").json() == before
    assert list((settings.data_dir / "files-being-added").iterdir()) == []


@not_as_root
def test_a_read_only_art_root_until_it_is_allowed(
    client: TestClient, shut: Path
) -> None:
    assert is_read_only(client)
    # Rare, and accepted: a folder in it does not count.
    assert os.access(shut / "Albums", os.W_OK)
    shut.chmod(0o755)
    assert not is_read_only(client)


@not_as_root
def test_an_art_root_whose_drive_is_away_is_not_read_only(
    client: TestClient, settings: Settings, shut: Path
) -> None:
    """The empty folder where it belongs often is, and adding says what is wrong."""
    shut.chmod(0o755)
    take_art_away(client, settings)
    shut.chmod(0o555)
    assert not is_read_only(client)


def test_an_art_root_that_is_not_there_is_not_read_only(
    client: TestClient, settings: Settings
) -> None:
    shutil.rmtree(settings.art_root)
    assert not is_read_only(client)
    assert not settings.art_root.exists()
    # Else there would be one more each time, for as long as the drive is away.
    assert not any((settings.data_dir / "files-being-added").glob("*"))


@pytest.mark.parametrize(
    ("number", "read_only"),
    [
        (errno.EROFS, True),
        (errno.EPERM, True),
        (errno.ENOSPC, False),
        (errno.EHOSTDOWN, False),
    ],
)
def test_only_a_refusal_to_write_counts(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    number: int,
    read_only: bool,
) -> None:
    def fail(hidden: Path) -> int:
        raise OSError(number, "Failed")

    monkeypatch.setattr(writing, "create", fail)
    assert is_read_only(client) is read_only


def test_a_read_only_drive_keeps_no_note(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Linux then refuses to remove even a file that is not there."""
    unlink = Path.unlink

    def refuse(self: Path, missing_ok: bool = False) -> None:
        if self.is_relative_to(settings.art_root):
            raise OSError(errno.EROFS, "Read-only file system")
        unlink(self, missing_ok)

    def fail(hidden: Path) -> int:
        raise OSError(errno.EROFS, "Read-only file system")

    monkeypatch.setattr(Path, "unlink", refuse)
    monkeypatch.setattr(writing, "create", fail)
    assert is_read_only(client)
    assert list((settings.data_dir / "files-being-added").iterdir()) == []


def test_a_data_directory_that_is_shut_is_no_matter_of_the_art_root(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def shut(note: Path, content: str) -> None:
        raise OSError(errno.EACCES, "Shut")

    monkeypatch.setattr(writing, "write_note", shut)
    assert not is_read_only(client)


def test_a_crash_while_looking_leaves_nothing_after_the_next_start(
    client_factory: ClientFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with client_factory() as client, monkeypatch.context() as patch:
        patch.setattr(FileBeingAdded, "undo", lambda self: None)
        is_read_only(client)
        assert len(hidden_files(settings.art_root)) == 1
    with client_factory():
        assert hidden_files(settings.art_root) == []
