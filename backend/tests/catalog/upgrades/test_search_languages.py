"""What a search finds in a catalog from before it looked in every language."""

from __future__ import annotations

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import rescan, wait_for_initial_scan
from support.recorded_catalog import ART, LENT_OUT, MOON, SEA, put_back

# The last structure in which a search only looked for the title in English.
ENGLISH_TITLES = 21


@pytest.mark.parametrize("path", [SEA, LENT_OUT], ids=["a work", "a missing work"])
def test_a_work_is_found_by_its_title_in_any_language(
    tmp_path: Path, path: str
) -> None:
    settings = Settings(art_root=tmp_path / "art", data_dir=tmp_path / "data")
    shutil.copytree(ART, settings.art_root)
    put_back(ENGLISH_TITLES, settings.data_dir)
    with closing(sqlite3.connect(settings.data_dir / "catalog.sqlite3")) as old:
        for language, title in (("en", "Ships"), ("nl", "Schepen"), ("und", "Navi")):
            old.execute(
                "INSERT OR REPLACE INTO artwork_texts (work, part, language, text,"
                " origin, outdated, kept, from_name) SELECT number, 'title', ?, ?,"
                ' \'{"type": "user"}\', 0, 0, 0 FROM (SELECT number, relative_path'
                " FROM artworks UNION SELECT number, relative_path FROM"
                " missing_artworks) WHERE relative_path = ?",
                (language, title, path),
            )
        old.commit()

    with TestClient(create_app(settings)) as client:
        # A scan that is asked for during the first one is that one, which can have looked
        # through the folder already.
        wait_for_initial_scan(client)
        (settings.art_root / LENT_OUT).parent.mkdir()
        shutil.copy(MOON, settings.art_root / LENT_OUT)
        rescan(client)
        for words in ("ships", "schepen", "navi", "navi schepen"):
            items = client.get("/api/art", params={"q": words}).json()["items"]
            assert [one["relative_path"] for one in items] == [path]
