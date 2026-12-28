"""The step to structure 12, in which identical files are one artwork.

It uses only what is in the catalog, because the art can be out of reach. Like every
step it stays as it is, so it has the tables of that structure as they were.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

from artwall.art_root.file_names import read_file_name, title_fallback
from artwall.artworks.periods import period_of
from artwall.artworks.search_text import name_key, searchable
from artwall.artworks.wall_order import wall_key
from artwall.catalog.upgrades.combining import Copy, Row, combine, status_rank

_ARTWORK_COLUMNS = """
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    tags TEXT NOT NULL,
    collections TEXT NOT NULL,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    artist_key TEXT NOT NULL,
    period TEXT NOT NULL,
    tag_keys TEXT NOT NULL,
    search_text TEXT NOT NULL,
    search_paths TEXT NOT NULL DEFAULT '',
    style_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    style TEXT,
    folder_kind TEXT NOT NULL,
    removed_tags TEXT NOT NULL,
    removed_collections TEXT NOT NULL,
    origins TEXT NOT NULL,
    curators_notes TEXT,
    curator_steps TEXT NOT NULL DEFAULT '[]',
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    title_from_name INTEGER NOT NULL DEFAULT 0,
    names_read TEXT NOT NULL DEFAULT '{}',
    description TEXT"""
# The old tables go once their rows are read, and their indexes with them.
_TABLES = (
    "DROP TABLE artworks",
    "DROP TABLE missing_artworks",
    f"CREATE TABLE artworks ({_ARTWORK_COLUMNS}, UNIQUE (relative_path))",
    "CREATE INDEX artworks_sha256 ON artworks (sha256)",
    "CREATE INDEX artworks_favorite ON artworks (favorite)",
    "CREATE INDEX artworks_catalog_order ON artworks (catalog_order, id)",
    f"CREATE TABLE missing_artworks ({_ARTWORK_COLUMNS})",
    """
    CREATE TABLE artwork_files (
        artwork_id TEXT NOT NULL,
        relative_path TEXT NOT NULL,
        sha256 TEXT NOT NULL,
        file_size INTEGER NOT NULL,
        modified_at REAL NOT NULL,
        missing INTEGER NOT NULL,
        mark TEXT,
        file_order INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (artwork_id, relative_path)
    )
    """,
    "CREATE INDEX artwork_files_path ON artwork_files (missing, relative_path)",
)
# Of the marks of all folders of an artwork, the last one here wins.
_MARKS = ("art", "other", "ai-image")


def combine_copies(connection: sqlite3.Connection) -> None:
    """Make identical files one artwork, whose ID is the hash alone."""
    marks = dict(connection.execute("SELECT folder, kind FROM folder_marks").fetchall())
    copies_of = _read_copies(connection)
    waiting = _read_queue(connection)
    for statement in _TABLES:
        connection.execute(statement)

    present = sorted(
        (
            copy.row["relative_path"]
            for copies in copies_of.values()
            for copy in copies
            if not copy.missing
        ),
        key=wall_key,
    )
    order = {path: rank for rank, path in enumerate(present)}
    for sha256, copies in copies_of.items():
        artwork_id = f"sha256:{sha256}"
        row = _combined(copies, marks, order)
        row["id"] = artwork_id
        if row["curation_status"] == "waiting":
            place = _place_in_queue(copies, waiting)
            if place is None or row["kind"] != "art":
                row["curation_status"] = "not-curated"
            else:
                place["artwork_id"] = artwork_id
                _insert(connection, "curator_queue", place)
        _insert(
            connection, "missing_artworks" if copies[0].missing else "artworks", row
        )
        for copy in copies:
            _insert(connection, "artwork_files", _file(artwork_id, copy, marks, order))
    _follow_ids(connection)
    connection.execute(
        "UPDATE catalog_commit SET count = (SELECT count(*) FROM artworks)"
    )
    # A page that is still open has to load the wall again.
    snapshot = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.execute(f"PRAGMA user_version = {snapshot + 1}")


def _read_copies(connection: sqlite3.Connection) -> dict[str, list[Copy]]:
    """Return the files with the same content, by its hash: those that are there in
    the order of the wall, and then the missing ones."""
    former: defaultdict[str, set[str]] = defaultdict(set)
    for former_id, artwork_id in connection.execute("SELECT * FROM former_ids"):
        former[artwork_id].add(former_id.split(":", 2)[-1])
    found: defaultdict[str, list[Copy]] = defaultdict(list)
    for table in ("artworks", "missing_artworks"):
        rows = [dict(row) for row in connection.execute(f"SELECT * FROM {table}")]
        for row in sorted(rows, key=lambda row: wall_key(row["relative_path"])):
            paths = {row["relative_path"], *former.get(row["id"], ())}
            found[row["sha256"]].append(
                _copy(row, paths, missing=table == "missing_artworks")
            )
    return found


def _copy(row: Row, paths: Iterable[str], *, missing: bool) -> Copy:
    """Return a file, with which details its name tells or an earlier one told."""
    filled_in = json.loads(row["origins"]).get("fields", {})
    is_a_name = "title" not in filled_in and row["title"] in map(title_fallback, paths)
    told = [named for path in paths if (named := read_file_name(path)) is not None]
    names_read = {
        name: row["relative_path"]
        for name in ("title", "artist", "year")
        if name not in filled_in
        and row[name] is not None
        and any(getattr(named, name) == row[name] for named in told)
    }
    if is_a_name:
        names_read["title"] = row["relative_path"]
    return Copy(row, missing, is_a_name, names_read)


def _combined(
    copies: Sequence[Copy], marks: Mapping[str, str], order: Mapping[str, int]
) -> Row:
    """Return the row of an artwork, but for its ID."""
    row = combine(copies)
    folder_marks = {_mark_of(copy.row["relative_path"], marks) for copy in copies}
    row["folder_kind"] = next(
        (mark for mark in reversed(_MARKS) if mark in folder_marks), "other"
    )
    if "kind" not in json.loads(row["origins"]).get("fields", {}):
        row["kind"] = row["folder_kind"]
    row["catalog_order"] = order.get(row["relative_path"], 0)
    # As structure 15 has these keys and periods, whose step leaves them as they are.
    row["artist_key"] = name_key(row["artist"] or "")
    row["period"] = period_of(row["year"])
    row["tag_keys"] = "".join(dict.fromkeys(map(_tag_entry, json.loads(row["tags"]))))
    row["style_key"] = name_key(row["style"] or "")
    row["search_text"] = _search_lines([row["title"], row["artist"] or ""])
    row["search_paths"] = _search_lines(
        copy.row["relative_path"] for copy in copies if not copy.missing
    )
    return row


def _tag_entry(tag: str) -> str:
    return f"\n{name_key(tag)}\n"


def _search_lines(lines: Iterable[str]) -> str:
    return "\n".join(" ".join(searchable(line).split()) for line in lines)


def _mark_of(path: str, marks: Mapping[str, str]) -> str | None:
    """Return the mark of the nearest folder around a file that has one."""
    folder = path.rpartition("/")[0]
    while folder and folder not in marks:
        folder = folder.rpartition("/")[0]
    return marks.get(folder)


def _file(
    artwork_id: str, copy: Copy, marks: Mapping[str, str], order: Mapping[str, int]
) -> Row:
    path = copy.row["relative_path"]
    return {
        "artwork_id": artwork_id,
        "relative_path": path,
        "sha256": copy.row["sha256"],
        "file_size": copy.row["file_size"],
        "modified_at": copy.row["modified_at"],
        "missing": copy.missing,
        "mark": _mark_of(path, marks),
        "file_order": 0 if copy.missing else order[path],
    }


def _insert(connection: sqlite3.Connection, table: str, row: Row) -> None:
    connection.execute(
        f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
        tuple(row.values()),
    )


def _read_queue(connection: sqlite3.Connection) -> dict[str, Row]:
    """Take the works out of the Curator's queue, by the IDs that they had."""
    rows = [dict(row) for row in connection.execute("SELECT * FROM curator_queue")]
    connection.execute("DELETE FROM curator_queue")
    return {row["artwork_id"]: row for row in rows}


def _place_in_queue(copies: Sequence[Copy], waiting: Mapping[str, Row]) -> Row | None:
    """Return the first place in the queue that a copy had, for all that the copies
    waited for. None when none of them waited.

    Without a match, the artwork gets back the furthest status that a copy had."""
    places = [waiting[copy.row["id"]] for copy in copies if copy.row["id"] in waiting]
    if not places:
        return None
    first = min(places, key=lambda place: (place["place"], place["added"]))
    choices = [place["choices"] for place in places]
    parts = {part for one in choices if one for part in json.loads(one)}
    earlier = [place["earlier"] for place in places]
    earlier += [copy.row["curation_status"] for copy in copies]
    return {
        **first,
        "busy": 0,
        # NULL is everything.
        "choices": None if None in choices else json.dumps(sorted(parts)),
        "earlier": min(
            (status for status in earlier if status != "waiting"), key=status_rank
        ),
    }


def _follow_ids(connection: sqlite3.Connection) -> None:
    """Let suggestions and links follow. An ID with the present content of its artwork
    needs no entry: leaving out its path gives the new ID."""
    works = connection.execute("SELECT * FROM list_suggestion_works").fetchall()
    connection.execute("DELETE FROM list_suggestion_works")
    connection.executemany(
        "INSERT OR IGNORE INTO list_suggestion_works (list_name, name_key, artwork_id)"
        " VALUES (?, ?, ?)",
        [(name, key, _new_id(artwork_id)) for name, key, artwork_id in works],
    )
    former = connection.execute(
        "SELECT former_id, artwork_id FROM former_ids"
    ).fetchall()
    connection.execute("DELETE FROM former_ids")
    connection.executemany(
        "INSERT INTO former_ids (former_id, artwork_id) VALUES (?, ?)",
        [
            (former_id, _new_id(artwork_id))
            for former_id, artwork_id in former
            if _new_id(former_id) != _new_id(artwork_id)
        ],
    )


def _new_id(artwork_id: str) -> str:
    """Leave the path out of an Artwork ID."""
    return ":".join(artwork_id.split(":", 2)[:2])
