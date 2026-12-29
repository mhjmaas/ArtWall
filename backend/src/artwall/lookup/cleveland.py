"""Reading how the Cleveland Museum of Art writes the artists of a work.

It gives "Claude Monet (French, 1840–1926)", and says apart from the name that a work is
only "after" or "attributed to" someone. Checked in 5,000 works on 2026-12-22.
"""

from __future__ import annotations

from typing import Any

from artwall.languages.words.english import WORDS
from artwall.languages.words.together import phrases_of

_NOT_BY_THEM = (
    *phrases_of(WORDS.by_another),
    *phrases_of(WORDS.unsure),
    "cast",
)
"""How a qualifier starts that says that a work is not surely by the artist. Others,
such as "and" and "firm of", say nothing against it."""


def with_plain_artists(work: object) -> object:
    """Return a work whose artists are only names, such as "Claude Monet" or
    "After Claude Monet". Anything that is not as expected stays as it is."""
    if not isinstance(work, dict) or not isinstance(work.get("creators"), list):
        return work
    return {**work, "creators": [_plain(one) for one in work["creators"]]}


def _plain(creator: Any) -> Any:
    if not isinstance(creator, dict) or not isinstance(creator.get("description"), str):
        return creator
    name = _without_life(creator["description"])
    qualifier = creator.get("qualifier")
    if isinstance(qualifier, str) and qualifier.lower().startswith(_NOT_BY_THEM):
        name = f"{qualifier[0].upper()}{qualifier[1:]} {name}"
    return {**creator, "description": name}


def _without_life(name: str) -> str:
    """Leave out the last parentheses, which may have others in them. Those before
    them belong to the name, as in "Sem (Georges Gourçat) (French, 1863–1934)"."""
    name = name.strip()
    if not name.endswith(")"):
        return name
    depth = 0
    for place in range(len(name) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(name[place], 0)
        if depth == 0:
            return name[:place].rstrip(" ,") or name
    return name
