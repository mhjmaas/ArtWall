"""The Curator's notes that a release stored as one text, after the upgrade."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.codes import codes_in, told
from artwall.core.config import Settings
from support.client import rescan
from support.edit_requests import detail
from support.files import make_image
from support.old_notes import (
    ADDED_SOURCE,
    APART,
    LONG_NAME,
    OTHER_TITLE,
    OTHERWISE,
    SPENT,
    WHOLE,
    WORDS,
)
from support.recorded_catalog import ART, LENT_OUT, MOON, SEA, put_back, recorded

FIRST_WITH_CODES, FIRST_IN_TWO_PARTS = 16, 17
OLDER = [one for one in recorded() if one < FIRST_IN_TWO_PARTS]


def keep_notes(
    connection: sqlite3.Connection, table: str, path: str, text: str
) -> None:
    """Store the notes of a work, as the older Artwall did."""
    changed = connection.execute(
        f"UPDATE {table} SET curators_notes = ? WHERE relative_path = ?", (text, path)
    )
    assert changed.rowcount == 1


def add_work(connection: sqlite3.Connection, path: str, file: Path) -> None:
    """Add a work of its own with a file, which is stored as the sea is otherwise."""
    hash_ = hashlib.sha256(file.read_bytes()).hexdigest()
    tables = [
        name
        for (name,) in connection.execute("SELECT name FROM sqlite_master")
        if name in ("artworks", "artwork_files")
    ]
    id_ = f"sha256:{hash_}" if len(tables) == 2 else f"sha256:{hash_}:{path}"
    for table in tables:
        key = "id" if table == "artworks" else "artwork_id"
        connection.execute(
            f"CREATE TEMP TABLE one AS SELECT * FROM {table} WHERE relative_path = ?",
            (SEA,),
        )
        connection.execute(
            f"UPDATE one SET {key} = ?, sha256 = ?, relative_path = ?",
            (id_, hash_, path),
        )
        connection.execute(f"INSERT INTO {table} SELECT * FROM one")
        connection.execute("DROP TABLE one")


def name_sources(connection: sqlite3.Connection, structure: int, *sources: str) -> None:
    """Have the steps of a work name sources, as an Artwall of that structure did."""
    steps = [
        told("source-searched", source=source, words="Winter")
        if structure >= FIRST_WITH_CODES
        else f"Searched {source} for “Winter”"
        for source in sources
    ]
    connection.execute(
        "UPDATE artworks SET curator_steps = ? WHERE relative_path = ?",
        (json.dumps(steps), SEA),
    )


def kept(work: dict[str, Any]) -> tuple[str | None, list[dict[str, Any]]]:
    return work["curators_notes"], work["artwalls_notes"]


@pytest.mark.parametrize("structure", OLDER)
def test_what_artwall_told_comes_apart_and_what_looks_like_it_stays(
    tmp_path: Path, structure: int
) -> None:
    art_root, data_dir = tmp_path / "art", tmp_path / "data"
    put_back(structure, data_dir)
    expected = {**APART, **{text: (text, []) for text in WHOLE}}
    paths = {f"Holland/{number}.png": text for number, text in enumerate(expected)}
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        for number, (path, text) in enumerate(paths.items()):
            make_image(art_root / path, (number, 0, 0))
            add_work(connection, path, art_root / path)
            keep_notes(connection, "artworks", path, text)
        name_sources(connection, structure, ADDED_SOURCE, LONG_NAME)
        connection.commit()

    settings = Settings(art_root=art_root, data_dir=data_dir)
    with TestClient(create_app(settings)) as client:
        rescan(client)
        found = {
            paths[one["relative_path"]]: kept(
                client.get(f"/api/art/{one['id']}").json()
            )
            for one in client.get("/api/art", params={"limit": 100}).json()["items"]
        }

    assert found == expected


@pytest.mark.parametrize("structure", [one for one in OLDER if one >= 12])
def test_the_notes_of_a_missing_work_come_apart_too(
    tmp_path: Path, structure: int
) -> None:
    art_root, data_dir = tmp_path / "art", tmp_path / "data"
    shutil.copytree(ART, art_root)
    put_back(structure, data_dir)
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        text = f"{OTHER_TITLE} {WORDS} {SPENT}"
        keep_notes(connection, "missing_artworks", LENT_OUT, text)
        connection.commit()

    settings = Settings(art_root=art_root, data_dir=data_dir)
    with TestClient(create_app(settings)) as client:
        rescan(client)
        (art_root / LENT_OUT).parent.mkdir()
        shutil.copy(MOON, art_root / LENT_OUT)
        rescan(client)
        words, below = kept(detail(client, LENT_OUT))

    assert words == WORDS
    assert below[0] == OTHERWISE
    assert [one["code"] for one in below[1:]] == ["web-searches-were-spent"]


def test_no_sentence_of_a_release_was_forgotten_here() -> None:
    every = json.dumps([codes for _, codes in APART.values()])
    codes = [*codes_in("curator-notes"), *codes_in("curator-gave-up")]
    assert [one for one in codes if f'"code": "{one}"' not in every] == []
