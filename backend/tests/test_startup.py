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
from artwall.core.config import Settings
from artwall.core.exceptions import StartError
from artwall.core.settings_file import SettingsFile
from artwall.curator.model.connection import Connection
from artwall.curator.model.store import ModelStore
from artwall.first_setup.store import SetupStore
from artwall.language_choice.store import LanguageStore
from artwall.lookup.asking.contact import ContactStore
from artwall.lookup.sources.store import SourceStore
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


NEW = {"language.json": LanguageStore}
"""Those that came after the first release, so that it wrote none."""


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


def test_a_model_that_was_tested_before_stays_ready_without_a_language(
    data_dir: Path,
) -> None:
    """Nobody tried yet how it writes, and what is stored does not say otherwise."""
    path = data_dir / "curator_model.json"
    released = json.loads(path.read_text(encoding="utf-8"))
    for line in released["test"]["lines"]:
        line["passed"] = True
    path.write_text(json.dumps(released), encoding="utf-8")
    prepare_data(data_dir)
    store = ModelStore(data_dir)
    tested = store.get().test
    assert tested is not None
    assert tested.ready
    assert tested.writing is None
    store.file.write(store.get())
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert "writing" not in stored["holds"]["test"]


@pytest.mark.parametrize("path", sorted(LATER.iterdir()), ids=lambda path: path.stem)
def test_a_file_of_a_later_structure_keeps_all_that_it_holds(
    tmp_path: Path, path: Path
) -> None:
    name = f"{path.stem.rpartition('-')[0]}.json"
    shutil.copy(path, tmp_path / name)
    prepare_data(tmp_path)
    file = (STORES | NEW)[name](tmp_path).file
    file.write(file.read())
    stored = json.loads((tmp_path / name).read_text(encoding="utf-8"))
    recorded = json.loads(path.read_text(encoding="utf-8"))
    if "structure" in recorded:
        stored, recorded = stored["holds"], recorded["holds"]
    assert without_new(stored, recorded) == recorded


@pytest.mark.parametrize("name", STORES | NEW)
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

    monkeypatch.setattr("artwall.curator.model.store.SettingsFile", upgrading)
    monkeypatch.setattr("artwall.lookup.sources.store.SettingsFile", upgrading)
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


@pytest.mark.parametrize(
    "setup",
    [
        '{"finished": true, "step": "ready"}',
        '{"finished": true, "step": null}',
        '{"finished": false, "step": "folders"}',
        '{"finished": false, "step": "model"}',
        "{broken",
    ],
)
def test_an_artwall_from_before_the_languages_stays_in_english(
    tmp_path: Path, setup: str
) -> None:
    """Whatever the browser of its user is in, also when they go on with the setup."""
    (tmp_path / "first_setup.json").write_text(setup, encoding="utf-8")
    prepare_data(tmp_path)

    store = LanguageStore(tmp_path)
    assert (store.is_chosen(), store.get()) == (True, "en")


@pytest.mark.parametrize("setup", [None, '{"finished": false, "step": "language"}'])
def test_a_new_artwall_is_not_given_a_language(
    tmp_path: Path, setup: str | None
) -> None:
    if setup:
        (tmp_path / "first_setup.json").write_text(setup, encoding="utf-8")
    prepare_data(tmp_path)

    assert not LanguageStore(tmp_path).is_chosen()


def test_a_chosen_language_stays_at_a_start(tmp_path: Path) -> None:
    SetupStore(tmp_path).finish()
    LanguageStore(tmp_path).keep("nl")
    prepare_data(tmp_path)

    assert LanguageStore(tmp_path).get() == "nl"
