"""Catalogs as each structure of a release had them, for the tests of upgrades.

Each is `tests/catalog/structures/<structure>.sql`, filled through the API with every
kind of thing that a user would miss. Record a new one after a change of the structure:

    cd backend && uv run python -m tests.support.recorded_catalog

Never record a structure again once a release has it.
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from artwall.core.codes import ToldCode

STRUCTURES = Path(__file__).parents[1] / "catalog" / "structures"
ART = STRUCTURES / "art"
SEA, TREES, SKY = "Holland/Sea.png", "Holland/Trees.png", "Sky.png"
# A copy of the sky that went missing as a Favorite, from structure 11 on.
GONE = "Lent out/Sky.png"
# A Favorite without any file left, from structure 12 on. Before that, every copy was
# an artwork of its own, so the sky above was one.
LENT_OUT = "Lent out/Moon.png"
MOON = STRUCTURES / "Moon.png"
# What the Curator did with the trees, from structure 16 on.
READ_TREES: ToldCode = {"code": "details-read", "values": {"title": "Trees"}}
# What Artwall tells below the notes on the trees, from structure 17 on: about the title,
# about the match, with a reason of the Curator, and that it gave up since.
BELOW_TREES: tuple[ToldCode, ...] = (
    {
        "code": "file-calls-it-otherwise",
        "values": {"own": "Trees", "other": "Bomen"},
    },
    {"code": "match-without-picture", "values": {"source": "Wikidata"}},
    {"code": "no-style-fits", "values": {"why": "It is a photo."}},
    {"code": "gave-up-after-time", "values": {}},
)

# What the Curator suggested for the tags, in Dutch and in English, from structure 24 on.
NONE = (None, None)
SUGGESTED = {
    "Golven": "De golven van de zee en het strand, als het hard waait.",
    "Waves": "The sea in motion, when there is a lot of wind.",
}


def recorded() -> list[int]:
    """Return the structures of which a catalog was recorded."""
    return sorted(int(path.stem) for path in STRUCTURES.glob("*.sql"))


def put_back(structure: int, data_dir: Path) -> None:
    """Make the recorded catalog, as that Artwall left it."""
    data_dir.mkdir(parents=True)
    script = (STRUCTURES / f"{structure}.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.executescript(script)


def tables(db_path: Path) -> dict[str, set[tuple[object, ...]]]:
    """Return the columns of every table and index, in no order, because an upgrade
    adds a column at the end."""
    with closing(sqlite3.connect(db_path)) as connection:
        found = connection.execute(
            "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall()
        return {
            name: {
                tuple(column)[1:] if kind == "table" else tuple(column)
                for column in connection.execute(f"PRAGMA {kind}_info({name})")
            }
            for kind, name in found
        }


def _record(folder: Path) -> None:
    from fastapi.testclient import TestClient

    from artwall.app import create_app
    from artwall.catalog.saving.curation import Curation, Suggested
    from artwall.catalog.schema import STRUCTURE_VERSION
    from artwall.core.config import Settings
    from support.client import wait_for_initial_scan
    from support.edit_requests import save
    from support.language_requests import speak
    from support.list_requests import (
        add,
        change,
        combine,
        lists,
        remove,
        rename,
        search,
    )

    # A copy, because Artwall puts its thumbnails beside the art.
    art, data_dir = folder / "art", folder / "data"
    shutil.copytree(ART, art)
    (art / GONE).parent.mkdir()
    shutil.copy(art / SKY, art / GONE)
    shutil.copy(MOON, art / LENT_OUT)
    app = create_app(Settings(art_root=art, data_dir=data_dir))
    with TestClient(app) as client:
        wait_for_initial_scan(client)
        details = {
            "title": "Zeegezicht",
            "artist": "Jan Étienne",
            "year": 1887,
            "description": "Ships that leave.",
            "tags": ["Boats"],
            "collections": ["Top 10"],
        }
        save(client, details, SEA)
        # From structure 21 on: a title in Dutch, and a description that is empty in it.
        in_dutch = {"title": "Zee", "description": None, "language": "nl"}
        save(client, in_dutch, SEA)
        works = client.get("/api/art").json()["items"]
        for one in works:
            if one["relative_path"] in (SKY, LENT_OUT):
                address = f"/api/art/{one['id']}/favorite"
                client.put(address, json={"favorite": True}).raise_for_status()
        # From structure 20 on: an artist whom only a missing work has.
        save(client, {"artist": "Anna Moon"}, LENT_OUT)
        (art / GONE).unlink()
        (art / LENT_OUT).unlink()
        client.post("/api/rescan").raise_for_status()
        # From structure 18 on: entries that were renamed, combined, and removed, and a
        # tag that was taken off.
        save(client, {"tags": ["evening", "night", "oil", "snow"]}, SKY)
        save(client, {"tags": ["evening", "night", "snow"]}, SKY)
        rename(client, "tags", "evening", "Dusk")
        combine(client, "tags", "night", "Dusk")
        remove(client, "tags", "snow")
        add(client, "tags", "Clouds")
        change(client, "tags", "Clouds", description="Any sky with clouds")
        add(client, "collections", "Old name")
        rename(client, "collections", "Old name", "New name")
        remove(client, "styles", "Cubism")
        # From structure 23 on: two tags that are both "haven" in Dutch, and kept apart.
        add(client, "tags", "haven")
        speak(client, "nl")
        [haven] = [one for one in lists(client)["tags"] if one["combine_into"]]
        kept = {"id": haven["id"], "into": haven["combine_into"]}
        client.post("/api/lists/tags/keep-both", json=kept).raise_for_status()
        speak(client, "en")
        search(client, "By the sea", tags=["Boats"], folders=["Holland"])
        # From structure 20 on, with an artist whom no work has.
        search(client, "By some", artists=["Jan Étienne", "Nobody's artist", "~none"])
        mark = {"folder": "Holland", "kind": "art"}
        client.put("/api/folders/mark", json=mark).raise_for_status()
        client.put("/api/file-names", json={"read": True}).raise_for_status()
        # Paused first, so that no work leaves the queue. Starting it over the API
        # needs a model.
        client.post("/api/curator/queue/pause").raise_for_status()
        catalog = app.state.catalog
        [trees] = [one["id"] for one in works if one["relative_path"] == TREES]
        # From structure 13 on. It waits again, because the queue holds one work.
        found = Curation(
            "curated",
            "Found it.",
            match_not_confirmed=True,
            artwalls_notes=BELOW_TREES,
            # From structure 24 on, with the language that they are in.
            suggestions=tuple(
                Suggested("tag", name, about) for name, about in SUGGESTED.items()
            ),
        )
        catalog.save_curation(trees, found)
        # From structure 16 on.
        catalog.keep_curator_steps(trees, [READ_TREES])
        catalog.queue.start_run()
        catalog.queue.add([trees], "first")
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        # From structure 25 on, and not over the API, because that asks the sources: an
        # order that waits, and what was asked before.
        [sea] = connection.execute(
            "SELECT number FROM artworks WHERE relative_path = ?", (SEA,)
        ).fetchone()
        page = "https://www.wikidata.org/wiki/Q1"
        for table, row in {
            # Since structure 27 the Curator carries it out, first with the names, and
            # since 28 with when it was asked for.
            "translation_orders": ("nl", 1, 2, 1, 1, 1_790_000_000.0),
            "languages_only_fetched": ("nl",),
            "names_to_translate": (
                "nl",
                "suggestion",
                "tag",
                0,
                "waves",
                *(1, 0, 0, 0, 0, 0, None),
            ),
            "list_suggestion_texts": ("tag", "golven", "en", "Swell", "swell", *NONE),
            # Since structure 26 with its place, and that it belongs to that order.
            "translation_queue": (
                sea,
                "nl",
                # Since structure 29 with what is made again of it.
                *(1, 1, 0, 0, 1, 1, 0, 0, 0, '["notes"]'),
            ),
            "names_asked": (sea, page, "nl"),
            "artists_asked": (1, "etienne", "nl"),
            "names_unanswered": (sea, "nl", "Wikidata", 0),
            # From structure 28 on: what came of the orders before.
            "ended_orders": ("en", 2, 1, 90.0, 0),
            "untranslated_works": (sea, "nl"),
            "untranslated_names": ("nl", "suggestion", "tag", 0, "golven"),
        }.items():
            marks = ", ".join("?" * len(row))
            connection.execute(f"INSERT INTO {table} VALUES ({marks})", row)
        connection.commit()
        lines = [
            *connection.iterdump(),
            *(
                f"PRAGMA {name} = {connection.execute(f'PRAGMA {name}').fetchone()[0]};"
                for name in ("application_id", "user_version")
            ),
        ]
    path = STRUCTURES / f"{STRUCTURE_VERSION}.sql"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Recorded {path}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parents[1]))
    with tempfile.TemporaryDirectory() as folder:
        _record(Path(folder))
