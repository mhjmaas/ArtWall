"""A picture is added with all that belongs to it, or nothing changes: when a disk or
the catalog fails at any step, and when Artwall ends there."""

from __future__ import annotations

import errno
import os
import shutil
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
from support.client import ClientFactory, rescan
from support.files import file_snapshot, make_image
from support.pictures_to_add import hidden_files, picture, put, save, saved, sent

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


def _at_commit(patch: pytest.MonkeyPatch, error: Exception) -> None:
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
    "at the commit": _at_commit,
}
step = pytest.mark.parametrize("fail", STEPS.values(), ids=STEPS)
NEW: dict[str, Any] = {"folder": "", "new_folder": "Klee", "holds": "ai-image"}
into = pytest.mark.parametrize(
    "where", [{"folder": "Albums", "kind": "art"}, NEW], ids=["there", "new folder"]
)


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


@into
@step
def test_a_failure_leaves_everything_as_it_was_and_trying_again_works(
    client: TestClient,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fail: Break,
    where: dict[str, Any],
) -> None:
    before = state(client, settings)
    id = sent(client, picture())["id"]
    with monkeypatch.context() as patch:
        fail(patch, OSError(errno.ENOSPC, "Full"))
        answer = put(client, id, **where)
    assert answer.status_code == 507, answer.text
    assert state(client, settings) == before
    assert list((settings.data_dir / "files-being-added").iterdir()) == []
    work = put(client, id, **where).json()["artwork"]
    folder = where.get("new_folder", "Albums")
    assert work["relative_path"] == f"{folder}/Harbor.jpg"


@into
@step
def test_a_crash_leaves_nothing_after_the_next_start(
    client_factory: ClientFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fail: Break,
    where: dict[str, Any],
) -> None:
    with client_factory() as client, monkeypatch.context() as patch:
        id = sent(client, picture())["id"]
        fail(patch, OSError(errno.EIO, "The power is off"))
        # Nothing tidies up any more.
        patch.setattr(FileBeingAdded, "undo", lambda self: None)
        patch.setattr(Path, "unlink", _gone)
        put(client, id, **where)
    with client_factory() as client:
        assert hidden_files(settings.art_root) == []
        klee = settings.art_root / "Klee"
        assert not klee.exists() or any(klee.iterdir())
        assert list((settings.data_dir / "files-being-added").iterdir()) == []
        # With its real name, the next scan found it. Then it is there already.
        saved(client, id)
        assert len(list(settings.art_root.rglob("Harbor*"))) == 1


def _gone(self: Path, missing_ok: bool = False) -> None:
    raise OSError(errno.EIO, "The power is off")


def test_something_that_was_put_in_a_new_folder_meanwhile_stays(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    klee = settings.art_root / "Klee"
    write = FileBeingAdded.write

    def and_theirs(self: FileBeingAdded, original: Path) -> None:
        write(self, original)
        (klee / "theirs.txt").touch()
        raise OSError(errno.EIO, "The disk is failing")

    monkeypatch.setattr(FileBeingAdded, "write", and_theirs)
    assert put(client, sent(client, picture())["id"], **NEW).status_code == 409
    assert [one.name for one in klee.iterdir()] == ["theirs.txt"]
    assert marked(settings) == []
    assert list((settings.data_dir / "files-being-added").iterdir()) == []


def test_an_empty_folder_that_was_there_stays(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a failure, and after a crash."""
    klee = settings.art_root / "Klee"
    klee.mkdir()
    with client_factory() as client, monkeypatch.context() as patch:
        id = sent(client, picture())["id"]
        STEPS["written"](patch, OSError(errno.EIO, "The power is off"))
        for where in ({"folder": "Klee", "holds": "art"}, NEW):
            assert put(client, id, **where).status_code == 409
            assert list(klee.iterdir()) == []
        patch.setattr(FileBeingAdded, "undo", lambda self: None)
        put(client, id, **NEW)
    with client_factory():
        assert list(klee.iterdir()) == []


def crash(
    client_factory: ClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    step: str,
    folder: str,
) -> None:
    """End Artwall after a step of adding a picture to a new folder in another one."""
    with client_factory() as client, monkeypatch.context() as patch:
        id = sent(client, picture())["id"]
        STEPS[step](patch, OSError(errno.EIO, "The power is off"))
        patch.setattr(FileBeingAdded, "undo", lambda self: None)
        put(client, id, **{**NEW, "folder": folder})


@pytest.mark.parametrize("step", ["folder made", "written"])
def test_a_new_folder_that_a_crash_left_waits_for_its_drive(
    client_factory: ClientFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    step: str,
) -> None:
    drive, away = settings.art_root / "Drive", settings.art_root.with_name("away")
    make_image(drive / "Sea.png", (1, 2, 3))
    crash(client_factory, monkeypatch, step, "Drive")
    # Where it was connected, an empty folder stays.
    drive.rename(away)
    drive.mkdir()
    with client_factory():
        assert (away / "Klee").is_dir()
    drive.rmdir()
    away.rename(drive)
    with client_factory():
        assert not (drive / "Klee").exists()


def test_a_folder_that_the_user_makes_again_after_a_crash_stays(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    klee = settings.art_root / "Klee"
    crash(client_factory, monkeypatch, "written", "")
    shutil.rmtree(klee)
    with client_factory():
        assert list((settings.data_dir / "files-being-added").iterdir()) == []
    klee.mkdir()
    with client_factory():
        assert klee.is_dir()


@into
def test_a_drive_that_drops_out_is_tidied_when_it_is_back(
    client_factory: ClientFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    where: dict[str, Any],
) -> None:
    drive, away = settings.art_root / "Drive", settings.art_root.with_name("away")
    make_image(drive / "Sea.png", (1, 2, 3))
    write = FileBeingAdded.write

    def drop_out(self: FileBeingAdded, original: Path) -> None:
        write(self, original)
        drive.rename(away)
        raise OSError(errno.EIO, "The drive is gone")

    with client_factory() as client, monkeypatch.context() as patch:
        patch.setattr(FileBeingAdded, "write", drop_out)
        id = sent(client, picture())["id"]
        assert put(client, id, **{**where, "folder": "Drive"}).status_code == 409
    assert len(hidden_files(away)) == 1
    away.rename(drive)
    with client_factory():
        assert [one.name for one in drive.iterdir()] == ["Sea.png"]


def test_a_problem_with_a_new_folder_is_about_the_one_around_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The new one is gone again by then."""
    STEPS["written"](monkeypatch, OSError(errno.EACCES, "Shut"))
    answer = put(client, sent(client, picture())["id"], **{**NEW, "folder": "Albums"})
    message = answer.json()["detail"]["message"]
    assert message.startswith("Artwall cannot write in “Albums”.")


def test_what_a_crash_left_waits_for_its_drive(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    away = settings.art_root.with_name("away")
    with client_factory() as client, monkeypatch.context() as patch:
        id = sent(client, picture())["id"]
        STEPS["written"](patch, OSError(errno.EIO, "The power is off"))
        patch.setattr(FileBeingAdded, "undo", lambda self: None)
        save(client, id, "Albums/Nested")
    nested = settings.art_root / "Albums" / "Nested"
    nested.rename(away)
    with client_factory():
        assert len(hidden_files(away)) == 1
    away.rename(nested)
    with client_factory():
        assert hidden_files(settings.art_root) == []


@pytest.mark.parametrize("links", [True, False])
def test_a_name_that_is_taken_in_the_last_moment_is_never_replaced(
    client: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch, links: bool
) -> None:
    if not links:
        no_links(monkeypatch)
    theirs = settings.art_root / "Albums" / "Harbor.jpg"
    give_name = FileBeingAdded.give_name

    def late(self: FileBeingAdded, name: str) -> Any:
        if name == theirs.name:
            theirs.write_text("theirs")
        return give_name(self, name)

    monkeypatch.setattr(FileBeingAdded, "give_name", late)
    content = picture()
    work = saved(client, sent(client, content)["id"])["artwork"]
    assert theirs.read_text() == "theirs"
    assert work["relative_path"] == "Albums/Harbor (2).jpg"
    assert work["title"] == "Harbor (2)"
    assert (settings.art_root / "Albums/Harbor (2).jpg").read_bytes() == content
    assert hidden_files(settings.art_root) == []


def test_a_new_file_has_the_rights_that_files_get_there(
    client: TestClient, settings: Settings
) -> None:
    usual = settings.art_root / "Albums" / "usual"
    usual.touch()
    saved(client, sent(client, picture())["id"])
    added = settings.art_root / "Albums" / "Harbor.jpg"
    assert added.stat().st_mode == usual.stat().st_mode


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
    client.app.state.scan_manager.note_change = lambda path: None  # type: ignore[attr-defined]
    for folder in settings.art_root.iterdir():
        if folder.is_dir() and not folder.name.startswith("."):
            shutil.rmtree(folder)
    (settings.art_root / "Albums").mkdir()
    before = file_snapshot(settings.art_root)
    for folder in ("", "Albums"):
        answer = save(client, sent(client, picture())["id"], folder)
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
    _at_commit(monkeypatch, error)
    answer = save(client, sent(client, picture())["id"])
    assert answer.json()["detail"]["kind"] == "own-disk-full"
    assert rescan(client)["total"] == 3


def test_a_file_with_both_of_its_names_goes_at_the_next_start(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The disk refuses to remove anything, right after the file got its name."""
    with client_factory() as client, monkeypatch.context() as patch:
        id = sent(client, picture())["id"]
        unlink = Path.unlink

        def refuse(self: Path, missing_ok: bool = False) -> None:
            if self.is_relative_to(settings.art_root):
                raise OSError(errno.EIO, "The disk is failing")
            unlink(self, missing_ok)

        patch.setattr(Path, "unlink", refuse)
        assert save(client, id).status_code == 409
        assert (settings.art_root / "Albums/Harbor.jpg").exists()
    with client_factory():
        assert hidden_files(settings.art_root) == []
        assert not (settings.art_root / "Albums/Harbor.jpg").exists()


def test_somebody_elses_empty_file_stays_after_a_crash(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    theirs = settings.art_root / "Albums" / "Harbor.jpg"
    with client_factory() as client, monkeypatch.context() as patch:
        id = sent(client, picture())["id"]

        def link(hidden: Path, path: Path) -> None:
            theirs.touch()
            raise OSError(errno.EIO, "The power is off")

        patch.setattr(writing, "link", link)
        patch.setattr(FileBeingAdded, "_take_reserved", _power_off)
        patch.setattr(FileBeingAdded, "undo", lambda self: None)
        save(client, id)
    with client_factory():
        assert theirs.exists()


def _power_off(self: FileBeingAdded, path: Path) -> None:
    raise OSError(errno.EIO, "The power is off")
