"""What the Curator did, as a release stored it in sentences, after the upgrade."""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog.upgrades.step_codes import STEPS
from artwall.catalog.upgrades.step_reasons import REASONS
from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from support.client import rescan
from support.edit_requests import detail
from support.old_steps import DONE, FAILED, SOURCES, WEB
from support.recorded_catalog import ART, LENT_OUT, MOON, SEA, put_back, recorded

UNKNOWN = [
    "Told everything",
    "Searched Wikidata for “Die Welle” and more",
    "Could not search Wikidata: It was a quiet day.",
    "could not search the web: Web search was switched off.",
    "",
]
"""What no release said, or not quite so."""

EVERY: dict[str, ToldCode] = {
    **DONE,
    **FAILED,
    **{
        f"Could not search The Museum: {why}": told(
            "source-not-searched", source="The Museum", why=code
        )
        for why, code in SOURCES.items()
    },
    **{
        f"Could not search the web: {why}": told("web-not-searched", why=code)
        for why, code in WEB.items()
    },
}


def keep_steps(data_dir: Path, table: str, path: str, steps: list[str]) -> None:
    """Store steps with a work, as the older Artwall did."""
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        changed = connection.execute(
            f"UPDATE {table} SET curator_steps = ? WHERE relative_path = ?",
            (json.dumps(steps), path),
        )
        assert changed.rowcount == 1
        connection.commit()


@pytest.mark.parametrize("structure", [one for one in recorded() if one < 16])
def test_the_steps_of_every_release_become_codes_and_others_stay(
    tmp_path: Path, structure: int
) -> None:
    """Also of a missing work, which is there again once its file returns."""
    art_root, data_dir = tmp_path / "art", tmp_path / "data"
    shutil.copytree(ART, art_root)
    put_back(structure, data_dir)
    keep_steps(data_dir, "artworks", SEA, [*EVERY, *UNKNOWN])
    has_missing = structure >= 12
    if has_missing:
        keep_steps(data_dir, "missing_artworks", LENT_OUT, ["Read the lists", "Hm"])

    settings = Settings(art_root=art_root, data_dir=data_dir)
    with TestClient(create_app(settings)) as client:
        rescan(client)
        assert detail(client, SEA)["curator_steps"] == [*EVERY.values(), *UNKNOWN]
        if has_missing:
            (art_root / LENT_OUT).parent.mkdir()
            shutil.copy(MOON, art_root / LENT_OUT)
            rescan(client)
            moon = detail(client, LENT_OUT)["curator_steps"]
            assert moon == [told("lists-read"), "Hm"]


def test_no_known_sentence_was_forgotten_here() -> None:
    codes = {code["code"] for code in (*DONE.values(), *FAILED.values())}
    assert STEPS.codes == codes
    every = json.dumps([*FAILED.values(), *SOURCES.values(), *WEB.values()])
    assert [one for one in REASONS.codes if f'"code": "{one}"' not in every] == []
