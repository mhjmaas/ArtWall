"""The styles that an artwork can have."""

from __future__ import annotations

import sqlite3

from artwall.artworks.search_text import name_key

# To choose from before any artwork has a style.
COMMON_STYLES = (
    "Abstract",
    "Abstract Expressionism",
    "Academic Art",
    "Art Deco",
    "Art Nouveau",
    "Baroque",
    "Cubism",
    "De Stijl",
    "Dutch Golden Age",
    "Expressionism",
    "Fauvism",
    "Impressionism",
    "Mannerism",
    "Minimalism",
    "Neoclassicism",
    "Neo-Impressionism",
    "Northern Renaissance",
    "Pop Art",
    "Post-Impressionism",
    "Realism",
    "Renaissance",
    "Rococo",
    "Romanticism",
    "Surrealism",
    "Symbolism",
    "Ukiyo-e",
)


def count_styles(connection: sqlite3.Connection) -> dict[str, int]:
    """Return the common and the used styles by name, with how many artworks each has.

    Those that only differ in letter case or spaces are one.
    """
    names = {name_key(name): name for name in COMMON_STYLES}
    counts = dict.fromkeys(names, 0)
    for name, count in connection.execute(
        "SELECT style, COUNT(*) FROM artworks WHERE style IS NOT NULL"
        " GROUP BY style ORDER BY COUNT(*) DESC, style"
    ):
        key = name_key(name)
        names.setdefault(key, name)
        counts[key] = counts.get(key, 0) + count
    return {names[key]: counts[key] for key in sorted(names)}


def find_style(connection: sqlite3.Connection, name: str) -> str | None:
    """Return a style as it is spelled in the list, or None if it is not there."""
    key = name_key(name)
    return next(
        (style for style in count_styles(connection) if name_key(style) == key), None
    )
