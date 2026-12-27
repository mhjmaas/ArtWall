"""The step to structure 15, in which the periods, and what stands for the works
without an artist or a style, are codes and no words that a user reads."""

from __future__ import annotations

import json
import sqlite3

from artwall.artworks.name_filters import NameField, filter_value, present_values
from artwall.artworks.periods import OLD_PERIODS, present_periods


def make_labels_codes(connection: sqlite3.Connection) -> None:
    """Change the periods and keys of every artwork, and the saved searches."""
    for table in ("artworks", "missing_artworks"):
        connection.executemany(
            f"UPDATE {table} SET period = ? WHERE period = ?",
            [(code, words) for words, code in OLD_PERIODS.items()],
        )
        for field in ("artist", "style"):
            connection.execute(
                f"UPDATE {table} SET {field}_key = ''"
                f" WHERE {field} IS NULL OR {field} = ''"
            )
    searches = connection.execute(
        "SELECT name, artists, styles, years FROM saved_searches"
    ).fetchall()
    connection.executemany(
        "UPDATE saved_searches SET artists = ?, styles = ?, years = ? WHERE name = ?",
        [
            (
                json.dumps(_values("artist", artists)),
                json.dumps(_values("style", styles)),
                json.dumps(present_periods(json.loads(years))),
                name,
            )
            for name, artists, styles, years in searches
        ],
    )
    # A page that is still open has to load the wall again.
    snapshot = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.execute(f"PRAGMA user_version = {snapshot + 1}")


def _values(field: NameField, names: str) -> list[str]:
    """Return what filters by the names of a list from before there were codes, when a
    name that starts as they do was only a name."""
    return present_values(
        field,
        [
            filter_value(field, name) if name.startswith("~") else name
            for name in json.loads(names)
        ],
    )
