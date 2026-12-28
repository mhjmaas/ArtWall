"""Keeping what sources answered: by address, for 30 days, up to 200 MB in all."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from artwall.lookup.asking import cache
from artwall.lookup.asking.cache import AnswerCache

DAY = 24 * 60 * 60


def age(data_dir: Path, days: float) -> None:
    """Make everything that is kept as old as this."""
    then = time.time() - days * DAY
    for path in (data_dir / "source-answers").iterdir():
        os.utime(path, (then, then))


def test_answer_is_kept_by_address(tmp_path: Path) -> None:
    kept = AnswerCache(tmp_path)
    kept.put("https://museum.example/search?q=bed", "json", b"[1]")
    assert kept.get("https://museum.example/search?q=bed", "json") == b"[1]"
    assert kept.get("https://museum.example/search?q=bed", "webp") is None
    assert kept.get("https://museum.example/search?q=chair", "json") is None
    # Also after a restart.
    assert AnswerCache(tmp_path).get("https://museum.example/search?q=bed", "json")


def test_answers_are_kept_for_thirty_days(tmp_path: Path) -> None:
    kept = AnswerCache(tmp_path)
    kept.put("a", "json", b"old")
    age(tmp_path, 29.9)
    assert kept.get("a", "json") == b"old"
    age(tmp_path, 30.1)
    assert kept.get("a", "json") is None
    assert list((tmp_path / "source-answers").iterdir()) == []


def test_too_old_answers_go_after_a_restart(tmp_path: Path) -> None:
    AnswerCache(tmp_path).put("a", "json", b"old")
    age(tmp_path, 31)
    AnswerCache(tmp_path).put("b", "json", b"new")
    assert [path.read_bytes() for path in (tmp_path / "source-answers").iterdir()] == [
        b"new"
    ]


def test_oldest_go_first_when_there_is_too_much(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cache, "MAX_BYTES", 250)
    kept = AnswerCache(tmp_path)
    for number, days in enumerate([3, 1, 2]):
        kept.put(str(number), "webp", bytes(100))
        then = time.time() - days * DAY
        os.utime(next(iter(sorted_by_age(tmp_path))), (then, then))
    kept.put("3", "json", bytes(100))
    assert [kept.get(str(number), "webp") is not None for number in range(3)] == [
        False,
        True,
        False,
    ]
    assert kept.get("3", "json") == bytes(100)


def test_details_of_pictures_go_before_what_is_older(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """They take the most room, and only save fetching a picture again."""
    monkeypatch.setattr(cache, "MAX_BYTES", 250)
    kept = AnswerCache(tmp_path)
    kept.put("a", "print", bytes(100))
    age(tmp_path, 3)
    kept.put("a", "details", bytes(100))
    kept.put("b", "json", bytes(100))

    assert kept.get("a", "details") is None
    assert kept.get("a", "print") == kept.get("b", "json") == bytes(100)


def sorted_by_age(data_dir: Path) -> list[Path]:
    """Return the kept files, the newest first."""
    paths = (data_dir / "source-answers").iterdir()
    return sorted(paths, key=lambda path: path.stat().st_mtime_ns, reverse=True)
