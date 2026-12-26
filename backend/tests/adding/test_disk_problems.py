"""What the user reads when a disk does not take a picture, or when all art is away."""

from __future__ import annotations

import errno
import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.adding import writing
from artwall.core.config import Settings
from support.client import rescan
from support.failing_disks import STEPS, at_commit, state
from support.files import file_snapshot
from support.pictures_to_add import picture, save, sent, take_art_away


@pytest.mark.parametrize(
    ("number", "status", "kind", "message"),
    [
        (
            errno.EACCES,
            409,
            "folder-shut",
            "Artwall cannot write in “Albums”. Choose another folder, or allow it and"
            " try again.",
        ),
        (
            errno.ENOSPC,
            507,
            "folder-full",
            "The disk with “Albums” is full. Make room on it and try again, or choose a"
            " folder on another disk.",
        ),
        (
            errno.EHOSTDOWN,
            409,
            "folder-gone",
            "“Albums” is not there now. Its drive may not be connected. Choose another"
            " folder, or try again.",
        ),
    ],
)
def test_each_problem_has_its_words(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    number: int,
    status: int,
    kind: str,
    message: str,
) -> None:
    STEPS["written"](monkeypatch, OSError(number, "Failed"))
    answer = save(client, sent(client, picture())["id"])
    assert answer.status_code == status
    assert answer.json()["detail"] == {"kind": kind, "message": message}


@pytest.mark.parametrize(
    "number", [errno.ENOENT, errno.EIO, errno.ENXIO, errno.ESTALE, errno.ETIMEDOUT]
)
def test_a_drive_can_be_gone_in_many_ways(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, number: int
) -> None:
    STEPS["written"](monkeypatch, OSError(number, "Failed"))
    answer = save(client, sent(client, picture())["id"])
    assert answer.json()["detail"]["kind"] == "folder-gone"


def test_an_error_that_tells_nothing_is_a_folder_that_is_shut_and_logged(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    STEPS["written"](monkeypatch, OSError(errno.EINVAL, "Not a name for this drive"))
    answer = save(client, sent(client, picture())["id"])
    assert answer.status_code == 409
    assert answer.json()["detail"]["kind"] == "folder-shut"
    assert "Not a name for this drive" in caplog.text


@pytest.mark.parametrize("at", [1, 2])
def test_a_full_disk_of_the_data_directory_is_not_that_of_the_folder(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch, at: int
) -> None:
    """Before the file is written, and before it gets its name."""
    before = state(client, settings)
    id = sent(client, picture())["id"]
    write_note, notes = writing.write_note, 0

    def full(note: Path, content: str) -> None:
        nonlocal notes
        notes += 1
        if notes == at:
            raise OSError(errno.ENOSPC, "Full")
        write_note(note, content)

    monkeypatch.setattr(writing, "write_note", full)
    answer = save(client, id)
    assert answer.status_code == 507
    assert answer.json()["detail"]["kind"] == "own-disk-full"
    assert state(client, settings) == before


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_a_folder_without_permission(client: TestClient, settings: Settings) -> None:
    folder = settings.art_root / "Albums"
    folder.chmod(0o555)
    try:
        answer = save(client, sent(client, picture())["id"])
    finally:
        folder.chmod(0o755)
    assert answer.json()["detail"]["kind"] == "folder-shut"


def test_nothing_is_added_while_all_art_is_away(
    client: TestClient, settings: Settings
) -> None:
    ids = [sent(client, picture())["id"] for _ in range(2)]
    take_art_away(client, settings)
    (settings.art_root / "Empty").mkdir()
    before = file_snapshot(settings.art_root)
    # Not that one folder is gone, because another one would be no better.
    for id, folder in zip(ids, ("Empty", "Albums"), strict=True):
        answer = save(client, id, folder)
        assert answer.json()["detail"] == {
            "kind": "art-folder-empty",
            "message": "Your art folder is empty now, so its drive may not be"
            " connected. Check that, and try again.",
        }
    assert file_snapshot(settings.art_root) == before


def test_a_full_disk_of_the_catalog(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = sqlite3.OperationalError("database or disk is full")
    error.sqlite_errorcode = sqlite3.SQLITE_FULL
    at_commit(monkeypatch, error)
    answer = save(client, sent(client, picture())["id"])
    assert answer.json()["detail"]["kind"] == "own-disk-full"
    assert rescan(client)["total"] == 3
