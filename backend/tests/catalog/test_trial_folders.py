"""The copies of the catalog that a trial leaves behind when it is killed."""

from __future__ import annotations

import signal
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from artwall.catalog.trial_folders import FOLDER, own_folder, remove_left_copies
from artwall.core.config import Settings
from support.client import ClientFactory

TRIAL = """
import sys, time
from pathlib import Path
from artwall.catalog.trial_folders import own_folder
with own_folder(Path(sys.argv[1])) as folder:
    (folder / "1").mkdir()
    (folder / "1" / "catalog.sqlite3").write_text("a copy")
    print(folder, flush=True)
    time.sleep(60)
"""


@contextmanager
def other_trial(around: Path) -> Iterator[tuple[subprocess.Popen[str], Path]]:
    """Run a trial in another process, which has a copy."""
    command = [sys.executable, "-c", TRIAL, str(around)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process:
        try:
            assert process.stdout is not None
            yield process, Path(process.stdout.readline().strip())
        finally:
            process.kill()


def killed_trial(around: Path) -> Path:
    """Return the folder that a trial left when the system killed it."""
    with other_trial(around) as (process, folder):
        process.send_signal(signal.SIGKILL)
        process.wait()
    assert (folder / "1" / "catalog.sqlite3").exists()
    return folder


def others_in(around: Path) -> set[Path]:
    """Put a report and what somebody else made beside the copies."""
    report = around / "trial-2026-12-01-120000.html"
    report.write_text("<!DOCTYPE html>")
    own = around / "catalog-copy-of-mine"
    own.mkdir()
    link = around / "catalog-copy-abcdefgh"
    link.symlink_to(own, target_is_directory=True)
    return {report, own, link}


def test_the_next_trial_removes_what_a_killed_one_left(tmp_path: Path) -> None:
    left = killed_trial(tmp_path)
    others = others_in(tmp_path)

    with own_folder(tmp_path) as folder:
        assert set(tmp_path.iterdir()) == {folder, *others}

    assert not left.exists()
    assert set(tmp_path.iterdir()) == others


def test_the_copy_of_a_trial_that_still_runs_stays(tmp_path: Path) -> None:
    with other_trial(tmp_path) as (_, running):
        remove_left_copies(tmp_path)
        with own_folder(tmp_path) as own:
            remove_left_copies(tmp_path)
            assert own.exists()
        assert (running / "1" / "catalog.sqlite3").exists()
    remove_left_copies(tmp_path)
    assert not running.exists()


def test_artwall_removes_it_when_it_starts(
    client_factory: ClientFactory, settings: Settings
) -> None:
    around = settings.data_dir / FOLDER
    left = killed_trial(around)
    others = others_in(around)
    with client_factory():
        assert not left.exists()
        assert set(around.iterdir()) == others


def test_without_any_trial_nothing_is_made(tmp_path: Path) -> None:
    remove_left_copies(tmp_path / "none")
    assert list(tmp_path.iterdir()) == []


def test_a_trial_that_fails_leaves_nothing(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError), own_folder(tmp_path):
        raise RuntimeError
    assert list(tmp_path.iterdir()) == []
