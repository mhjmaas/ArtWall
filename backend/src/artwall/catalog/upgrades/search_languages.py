"""The step to structure 22, in which a search finds a work by its title in every language.

Until then the text to search in only had the title that shows in English.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict

from artwall.artworks.search_text import search_lines


def search_every_title(connection: sqlite3.Connection) -> None:
    """Fill in the titles of every artwork, also of the missing ones. Most have a single
    one, which is there already."""
    titles: defaultdict[int, list[str]] = defaultdict(list)
    for work, title in connection.execute(
        "SELECT work, text FROM artwork_texts WHERE part = 'title' AND work IN"
        " (SELECT work FROM artwork_texts WHERE part = 'title' AND text != ''"
        " GROUP BY work HAVING count(*) > 1)"
    ):
        titles[work].append(title)
    texts = [(search_lines(those), work) for work, those in titles.items()]
    for table in ("artworks", "missing_artworks"):
        connection.executemany(
            f"UPDATE {table} SET search_text = ? WHERE number = ?", texts
        )
    # A page that is still open has to load the wall again.
    snapshot = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.execute(f"PRAGMA user_version = {snapshot + 1}")
