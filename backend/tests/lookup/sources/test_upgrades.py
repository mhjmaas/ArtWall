"""What an update does with the sources that an older Artwall stored."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from artwall.lookup.sources.source import CLEVELAND_ID, RIJKSMUSEUM_ID, STARTING_SOURCES
from artwall.lookup.sources.store import SourceStore

RELEASED = Path(__file__).parents[2] / "settings" / "sources.json"
MUSEUMS = ("art-institute-of-chicago", "the-met")
COPY = "sources-before-upgrade.json"


@pytest.fixture
def stored() -> list[dict[str, Any]]:
    """The sources as the first release stored them."""
    sources: list[dict[str, Any]] = json.loads(RELEASED.read_text(encoding="utf-8"))
    return sources


def after_update(data_dir: Path, stored: list[dict[str, Any]]) -> SourceStore:
    """Store the sources as the first release did, and update."""
    (data_dir / "sources.json").write_text(json.dumps(stored), encoding="utf-8")
    store = SourceStore(data_dir)
    assert store.file.check()
    return store


def test_cleveland_comes_after_the_other_museums(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    """As a new library has it, and the others are as they were."""
    sources = after_update(tmp_path, stored).list()
    ids = [one.id for one in sources]
    assert ids[:4] == ["wikidata", *MUSEUMS, CLEVELAND_ID]
    assert sources[3] == STARTING_SOURCES[2]
    added = (CLEVELAND_ID, RIJKSMUSEUM_ID)
    assert [one for one in ids if one not in added] == [one["id"] for one in stored]


def test_it_is_off_when_the_other_museums_are(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    for one in stored:
        one["enabled"] = one["id"] not in MUSEUMS
    assert after_update(tmp_path, stored).get(CLEVELAND_ID).enabled is False


def test_a_user_who_removed_the_museums_does_not_get_it(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    kept = [one for one in stored if one["id"] not in MUSEUMS]
    sources = after_update(tmp_path, kept).list()
    ids = [one.id for one in sources if one.id != RIJKSMUSEUM_ID]
    assert ids == [one["id"] for one in kept]


@pytest.mark.parametrize(
    "own",
    [
        {"name": "cleveland  museum of art"},
        {"search_address": "https://openaccess-api.clevelandart.org/api/?q={query}"},
    ],
    ids=["name", "server"],
)
def test_a_user_who_added_it_keeps_their_own(
    tmp_path: Path, stored: list[dict[str, Any]], own: dict[str, str]
) -> None:
    added = {**stored[1], "id": "own", "name": "Mine", **own}
    sources = after_update(tmp_path, [*stored, added]).list()
    assert CLEVELAND_ID not in [one.id for one in sources]
    assert sources[-1].id == "own"


def test_it_does_not_come_back_once_it_is_removed(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    after_update(tmp_path, stored).remove(CLEVELAND_ID)
    again = SourceStore(tmp_path)
    assert again.file.check() is False
    assert CLEVELAND_ID not in [one.id for one in again.list()]


def test_a_removed_key_does_not_stay_in_the_copy(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    """The copy stays for as long as it has no other keys than the sources."""
    own = {**stored[1], "id": "own", "name": "Mine", "key": "s3cret"}
    store = after_update(tmp_path, [*stored, own])
    store.set_enabled("the-met", False)
    assert "s3cret" in (tmp_path / COPY).read_text(encoding="utf-8")
    store.remove("own")
    assert not (tmp_path / COPY).exists()
    assert "s3cret" not in (tmp_path / "sources.json").read_text(encoding="utf-8")


def test_the_rijksmuseum_comes_after_the_other_museums(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    store = after_update(tmp_path, stored)
    ids = [one.id for one in store.list()]
    assert ids[:5] == ["wikidata", *MUSEUMS, CLEVELAND_ID, RIJKSMUSEUM_ID]
    assert store.get(RIJKSMUSEUM_ID).enabled
    store.set_enabled(RIJKSMUSEUM_ID, False)
    assert SourceStore(tmp_path).get(RIJKSMUSEUM_ID).enabled is False


@pytest.mark.parametrize("removed", [False, True], ids=["off", "removed"])
def test_it_is_off_for_a_user_who_wants_no_museums(
    tmp_path: Path, stored: list[dict[str, Any]], removed: bool
) -> None:
    others = [one for one in stored if one["id"] not in MUSEUMS]
    off = [{**one, "enabled": False} for one in stored if one["id"] in MUSEUMS]
    store = after_update(tmp_path, others if removed else [*off, *others])
    assert store.get(RIJKSMUSEUM_ID).enabled is False


def test_it_waits_while_a_source_of_the_user_has_its_name(
    tmp_path: Path, stored: list[dict[str, Any]]
) -> None:
    """Otherwise no change to any source could be stored."""
    own = {**stored[1], "id": "own", "name": "rijksmuseum"}
    store = after_update(tmp_path, [*stored, own])
    assert RIJKSMUSEUM_ID not in [one.id for one in store.list()]
    store.change("own", lambda source: replace(source, name="Mine"))
    assert store.get(RIJKSMUSEUM_ID).built_in
