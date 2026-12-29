"""Test helpers for sidecars, and for what the catalog has of their names."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from support.artist_names import catalog_of

HARBOR = "Albums/Harbor.png"
DUTCH = {
    "language": "nl",
    "title": "De haven",
    "artist": "Jeroen van Aken",
    "description": "Schepen in de avond.",
    "tags": ["schepen"],
    "collections": ["Zeegezichten"],
}


def write_sidecar(art_root: Path, picture: str, fields: object) -> None:
    """Give a picture a sidecar, in place of the one that it has."""
    sidecar = (art_root / picture).with_suffix(".json")
    sidecar.write_text(json.dumps(fields), encoding="utf-8")


def describe(art_root: Path, picture: str, **fields: object) -> None:
    """Give a picture a sidecar with these fields."""
    write_sidecar(art_root, picture, fields)


def called(client: TestClient, name: str) -> dict[str, str]:
    """Return the names of the one artist, tag, or collection that has this name in any
    language, by language."""
    with catalog_of(client) as connection:
        rows = connection.execute(
            "SELECT entry_id, language, text FROM entry_texts WHERE part = 'name'"
            " AND entry_id IN (SELECT entry_id FROM entry_texts WHERE text = ?)",
            (name,),
        ).fetchall()
    assert len({entry_id for entry_id, _, _ in rows}) == 1, [tuple(one) for one in rows]
    return {language: text for _, language, text in rows}
