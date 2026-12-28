"""Asking the Curator for entries of a proposal that came in another language."""

from __future__ import annotations

from artwall.catalog.lists.suggestions import ProposedLists
from artwall.curator.writing import called

IN_ITS_LANGUAGE = (
    "Write these entries in {language}, and propose the complete lists again: {names}."
)
MOST_NAMED = 20
"""How many entries in another language the Curator is told by name."""


def another_language_in(lists: ProposedLists, language: str) -> str:
    """Tell which entries are not in the language to write in, or nothing."""
    names = [
        f"“{entry.name}”"
        for entries in lists.values()
        for entry in entries
        if entry.language != language
    ]
    if not names:
        return ""
    if len(names) > MOST_NAMED:
        names = [*names[:MOST_NAMED], f"and {len(names) - MOST_NAMED} more"]
    return IN_ITS_LANGUAGE.format(language=called(language), names=", ".join(names))
