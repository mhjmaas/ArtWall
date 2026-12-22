"""What an update does with a file of settings."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter

from artwall.core.settings_file import (
    SettingsFile,
    SettingsStructureError,
    UnreadableSettingsError,
)


@dataclass(frozen=True)
class Room:
    name: str
    walls: tuple[int, ...] = ()


FORM = TypeAdapter(Room)


def renamed(holds: Any) -> Any:
    return {"name": holds["title"], "walls": holds.get("walls", [])}


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "room.json"


def put(path: Path, content: object) -> bytes:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(content))
    return path.read_bytes()


def test_settings_come_back_and_only_this_user_can_read_them(path: Path) -> None:
    file = SettingsFile(path, FORM)
    with pytest.raises(FileNotFoundError):
        file.read()
    file.write(Room("Étude", (3, 4)))
    assert SettingsFile(path, FORM).read() == Room("Étude", (3, 4))
    assert path.stat().st_mode & 0o777 == 0o600
    assert [one.name for one in path.parent.iterdir()] == ["room.json"]


def test_an_older_file_is_upgraded_once_and_a_copy_of_it_is_kept(path: Path) -> None:
    before = put(path, {"title": "Hall", "walls": [2]})
    file = SettingsFile(path, FORM, steps=[renamed])
    assert file.read() == Room("Hall", (2,))
    assert path.with_name("room-before-upgrade.json").read_bytes() == before
    assert json.loads(path.read_text()) == {
        "structure": 2,
        "holds": {"name": "Hall", "walls": [2]},
    }
    after = path.read_bytes()
    assert SettingsFile(path, FORM, steps=[renamed]).read() == Room("Hall", (2,))
    assert path.read_bytes() == after


def test_a_step_that_fails_leaves_the_file_and_says_nothing_of_what_is_in_it(
    path: Path,
) -> None:
    before = put(path, {"secret-key": 1})
    with pytest.raises(SettingsStructureError, match="could not be upgraded") as told:
        SettingsFile(path, FORM, steps=[renamed]).check()
    assert "secret-key" not in str(told.value)
    assert str(path) in str(told.value)
    assert path.read_bytes() == before


def test_a_file_of_a_newer_artwall_is_refused_and_left_alone(path: Path) -> None:
    before = put(path, {"structure": 2, "holds": {"title": "Hall"}})
    with pytest.raises(SettingsStructureError, match="newer version of Artwall"):
        SettingsFile(path, FORM).check()
    assert path.read_bytes() == before


@pytest.mark.parametrize("content", [b"{", b'{"walls": "x"}', b"\xff"])
def test_a_broken_file_is_not_told_apart_from_its_contents(
    path: Path, content: bytes
) -> None:
    path.parent.mkdir()
    path.write_bytes(content)
    file = SettingsFile(path, FORM)
    # Its own page tells about it, and the rest of Artwall works.
    file.check()
    with pytest.raises(UnreadableSettingsError, match="room.json could not be read"):
        file.read()
    assert path.read_bytes() == content


def test_removing_a_file_removes_the_copy_with_the_same_keys(path: Path) -> None:
    put(path, {"title": "Hall"})
    file = SettingsFile(path, FORM, steps=[renamed])
    file.read()
    file.remove()
    file.remove()
    assert list(path.parent.iterdir()) == []


def test_the_copy_can_be_removed_alone(path: Path) -> None:
    put(path, {"title": "Hall"})
    file = SettingsFile(path, FORM, steps=[renamed])
    file.read()
    file.remove_copy()
    file.remove_copy()
    assert list(path.parent.iterdir()) == [path]
    assert file.read() == Room("Hall")
