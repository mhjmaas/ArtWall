"""The settings files of a release, and what every later Artwall does with them."""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from artwall.core.exceptions import StartError
from artwall.core.settings_file import SettingsFile
from artwall.curator.connection import Connection
from artwall.curator.store import ModelStore
from artwall.first_setup.store import SetupStore
from artwall.lookup.contact import ContactStore
from artwall.lookup.store import SourceStore
from artwall.sending.frames.store import FrameStore
from artwall.startup import prepare_data
from support.files import file_snapshot

RELEASED = Path(__file__).parent / "settings"
"""Files as the first release wrote them, with everything filled in. When a store
cannot read or keep one any more, it needs a step in its SettingsFile. Never change
them once a release has them."""

STORES = {
    "contact.json": ContactStore,
    "curator_model.json": ModelStore,
    "first_setup.json": SetupStore,
    "frames.json": FrameStore,
    "sources.json": SourceStore,
}

LATER = Path(__file__).parent / "later_settings"
"""Files of each structure since, as `<name>-<structure>.json`, by the same rule."""


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    shutil.copytree(RELEASED, tmp_path / "data")
    return tmp_path / "data"


def without_new(stored: Any, released: Any) -> Any:
    """Leave out what a later Artwall added, which a user cannot miss."""
    if isinstance(released, dict) and isinstance(stored, dict):
        return {
            name: without_new(value, released[name])
            for name, value in stored.items()
            if name in released
        }
    if isinstance(released, list) and isinstance(stored, list):
        ids = [one["id"] for one in released if isinstance(one, dict) and "id" in one]
        if ids:
            stored = [one for one in stored if one["id"] in ids]
        pairs = zip(stored, released, strict=True)
        return [without_new(one, other) for one, other in pairs]
    return stored


def test_every_store_has_a_released_file() -> None:
    assert {path.name for path in RELEASED.iterdir()} == set(STORES)


@pytest.mark.parametrize("name", STORES)
def test_an_update_keeps_all_that_a_file_holds(data_dir: Path, name: str) -> None:
    prepare_data(data_dir)
    file = STORES[name](data_dir).file
    file.write(file.read())  # As any change of the settings does.
    released = json.loads((RELEASED / name).read_text(encoding="utf-8"))
    stored = json.loads((data_dir / name).read_text(encoding="utf-8"))
    if "structure" in stored:
        stored = stored["holds"]
    assert without_new(stored, released) == released


@pytest.mark.parametrize("path", sorted(LATER.iterdir()), ids=lambda path: path.stem)
def test_a_file_of_a_later_structure_keeps_all_that_it_holds(
    tmp_path: Path, path: Path
) -> None:
    name = f"{path.stem.rpartition('-')[0]}.json"
    shutil.copy(path, tmp_path / name)
    prepare_data(tmp_path)
    file = STORES[name](tmp_path).file
    file.write(file.read())
    stored = json.loads((tmp_path / name).read_text(encoding="utf-8"))
    recorded = json.loads(path.read_text(encoding="utf-8"))
    assert without_new(stored["holds"], recorded["holds"]) == recorded["holds"]


@pytest.mark.parametrize("name", STORES)
def test_a_file_of_a_newer_artwall_keeps_it_from_starting(
    tmp_path: Path, name: str
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / name).write_text('{"structure": 1000, "holds": {"key": "secret"}}')
    before = file_snapshot(data_dir)
    settings = Settings(art_root=tmp_path, data_dir=data_dir)
    with (
        pytest.raises(StartError, match="Update Artwall") as refused,
        TestClient(create_app(settings)),
    ):
        pass
    assert name in str(refused.value)
    assert "secret" not in str(refused.value)
    # No new catalog either.
    assert file_snapshot(data_dir) == before


def test_a_failed_upgrade_of_one_leaves_all_of_them_as_they_were(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The version from before has to be able to start again."""
    before = {name: (data_dir / name).read_bytes() for name in STORES}

    def upgrading(path: Path, form: Any, steps: Any = ()) -> SettingsFile[Any]:
        return SettingsFile(path, form, steps=[*steps, lambda holds: holds])

    monkeypatch.setattr("artwall.curator.store.SettingsFile", upgrading)
    monkeypatch.setattr("artwall.lookup.store.SettingsFile", upgrading)
    (data_dir / "catalog.sqlite3").write_bytes(b"")
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.execute("CREATE TABLE artworks (id TEXT)")
        connection.execute("PRAGMA application_id = 1000")
    with pytest.raises(StartError, match="The catalog"):
        prepare_data(data_dir)
    assert {name: (data_dir / name).read_bytes() for name in STORES} == before


def test_removing_the_model_leaves_no_copy_with_its_key(data_dir: Path) -> None:
    copy = data_dir / "curator_model-before-upgrade.json"
    copy.write_bytes((data_dir / "curator_model.json").read_bytes())
    ModelStore(data_dir, defaults=Connection("http://127.0.0.1:9/v1", "any")).remove()
    assert not copy.exists()
    assert "model-key" not in (data_dir / "curator_model.json").read_text()


NOT_TRIED = "Not tried, because it does not answer."
CONVERSATION = "The program that runs the model may allow too short a conversation."


@pytest.mark.parametrize(
    ("line", "note", "now"),
    [
        ("answers", "in 2.0 seconds", told("model-answered", seconds=2.0)),
        ("answers", "in 12.3 seconds", told("model-answered", seconds=12.3)),
        ("tools", "", None),
        (
            "tools",
            "It did not use the tools that Artwall gave it.",
            told("tools-not-used"),
        ),
        (
            "long",
            f"The beginning of a long message got lost. {CONVERSATION}",
            told("long-message-forgotten"),
        ),
        (
            "long",
            f"A long message was too long for it. {CONVERSATION}",
            told("long-message-refused"),
        ),
        (
            "pictures",
            "Without pictures, the Curator works with names and sources only.",
            told("pictures-not-seen"),
        ),
        ("steps", "which makes it faster", told("steps-make-faster")),
        (
            "steps",
            "Without it, the Curator works more slowly.",
            told("steps-not-together"),
        ),
        ("long", NOT_TRIED, told("not-tried")),
        ("tools", "It called none", "It called none"),
        ("tools", f"{NOT_TRIED} Or so.", f"{NOT_TRIED} Or so."),
    ],
)
def test_a_model_that_was_tested_stays_tested_with_the_same_lines(
    data_dir: Path, line: str, note: str, now: ToldCode | str | None
) -> None:
    """With words that no release had, a line stays as it is."""
    test = {"lines": [{"id": line, "passed": True, "note": note}], "problem": None}
    stored_test(data_dir, test)

    prepare_data(data_dir)

    test_now = ModelStore(data_dir).get().test
    assert test_now is not None
    assert [(one.id, one.passed, one.note) for one in test_now.lines] == [
        (line, True, now)
    ]


@pytest.mark.parametrize(
    ("part", "message", "advice", "now"),
    [
        (
            "address",
            "Something answers, but not as a model server",
            "Check the address. It often ends in /v1.",
            told("no-model-server"),
        ),
        (
            None,
            "The model server answered with an error",
            "",
            told("model-server-error"),
        ),
        (None, "Its answer was far too long", "", told("model-answer-too-long")),
        (
            None,
            "It did not answer within 15 minutes",
            "",
            told("model-silent", seconds=900),
        ),
        (
            None,
            "It did not answer within 2.5 minutes",
            "",
            told("model-silent", seconds=150),
        ),
        (
            None,
            "It did not answer within 0.5 seconds",
            "",
            told("model-silent", seconds=0.5),
        ),
        (
            "address",
            "Nothing answers at this address",
            "Check it, and whether the computer with the model is on.",
            told("nothing-at-model-address"),
        ),
        (
            None,
            "Its answer broke off before it was complete",
            "",
            told("model-answer-broke-off"),
        ),
        (
            "key",
            "The address does not accept this key",
            "Check it, or enter another one.",
            told("model-key-refused"),
        ),
        (
            "key",
            "The address asks for a key",
            "Enter it above.",
            told("model-key-needed"),
        ),
        (
            "model",
            "The address has no model with this name",
            "Choose one of its models.",
            told("model-not-at-address"),
        ),
        (
            "address",
            "Its answer could not be read",
            "Check that the address is the one of a model server.",
            told("model-answer-unreadable"),
        ),
        ("key", "Not in any release", "Stay.", "Not in any release. Stay."),
    ],
)
def test_what_was_wrong_with_a_model_stays_known(
    data_dir: Path, part: str | None, message: str, advice: str, now: ToldCode | str
) -> None:
    said = f"{message}. {advice}".strip()
    stored_test(
        data_dir,
        {
            "lines": [{"id": "answers", "passed": False, "note": said}],
            "problem": {"part": part, "message": message, "advice": advice},
        },
    )

    prepare_data(data_dir)

    stored = ModelStore(data_dir).get()
    assert stored.test is not None and stored.test.problem is not None
    assert (stored.test.problem.part, stored.test.problem.told) == (part, now)
    assert stored.test.lines[0].note == now
    # The rest is there too.
    assert (stored.connection.key, stored.use_anyway) == ("model-key", True)


def stored_test(data_dir: Path, test: dict[str, Any]) -> None:
    """Put the result of a test in the file of the model, as a release had it."""
    file = data_dir / "curator_model.json"
    stored = json.loads(file.read_text(encoding="utf-8"))
    file.write_text(json.dumps({**stored, "test": test}), encoding="utf-8")
