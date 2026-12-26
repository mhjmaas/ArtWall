"""Disks and a catalog that fail at any step of adding a picture, and what has to be as
it was then."""

from __future__ import annotations

import errno
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.adding import writing
from artwall.adding.writing import FileBeingAdded
from artwall.catalog.files import adding
from artwall.core.config import Settings
from artwall.core.database import connect_database
from support.files import file_snapshot

Break = Callable[[pytest.MonkeyPatch, Exception], None]


def _after(owner: Any, name: str) -> Break:
    """Fail right after a step was done."""

    def break_it(patch: pytest.MonkeyPatch, error: Exception) -> None:
        original = getattr(owner, name)

        def step(*given: Any) -> None:
            original(*given)
            raise error

        patch.setattr(owner, name, step)

    return break_it


def _without_links(owner: Any, name: str) -> Break:
    """Fail after a step on a drive that has no links."""

    def break_it(patch: pytest.MonkeyPatch, error: Exception) -> None:
        no_links(patch)
        _after(owner, name)(patch, error)

    return break_it


def at_commit(patch: pytest.MonkeyPatch, error: Exception) -> None:
    @contextmanager
    def connect(data_dir: Path, db_path: Path) -> Iterator[sqlite3.Connection]:
        with connect_database(data_dir, db_path) as connection:
            before = connection.total_changes
            yield connection
            if connection.total_changes != before:
                raise error

    patch.setattr(adding, "connect_database", connect)


def _before_replacing(patch: pytest.MonkeyPatch, error: Exception) -> None:
    def rename(hidden: Path, path: Path) -> None:
        raise error

    no_links(patch)
    patch.setattr(writing, "rename", rename)


def no_links(patch: pytest.MonkeyPatch) -> None:
    def link(hidden: Path, path: Path) -> None:
        raise OSError(errno.ENOTSUP, "No links here")

    patch.setattr(writing, "link", link)


STEPS: dict[str, Break] = {
    "noted": _after(FileBeingAdded, "note"),
    "folder made": _after(FileBeingAdded, "make_folder"),
    "written": _after(FileBeingAdded, "write"),
    "in the catalog": _after(adding, "_hang"),
    "named": _after(FileBeingAdded, "give_name"),
    "reserved": _before_replacing,
    "renamed": _without_links(writing, "rename"),
    "followed": _after(adding, "_follow_file"),
    "at the commit": at_commit,
}



def marked(settings: Settings) -> list[Any]:
    """Return every mark, because Settings does not show that of an empty folder."""
    database = settings.data_dir / "catalog.sqlite3"
    with connect_database(settings.data_dir, database) as connection:
        return [tuple(row) for row in connection.execute("SELECT * FROM folder_marks")]


def state(client: TestClient, settings: Settings) -> Any:
    status = client.get("/api/scan/status").json()
    return (
        file_snapshot(settings.art_root),
        sorted(settings.art_root.rglob("*")),
        client.get("/api/art").json(),
        client.get("/api/folders").json(),
        marked(settings),
        client.get("/api/lists").json(),
        client.get("/api/curator/queue").json(),
        [status[name] for name in ("committed_at", "count", "snapshot")],
    )
