"""Asking the Curator for entries of a proposal that came in another language."""

from __future__ import annotations

from artwall.catalog.lists.proposing.proposed import ProposedLists
from artwall.curator.writing import called
from artwall.languages.telling import stray_in

IN_ITS_LANGUAGE = (
    "Write these entries in {language}, and propose the complete lists again: {names}."
)
MOST_NAMED = 20
"""How many entries in another language the Curator is told by name."""


def another_language_in(lists: ProposedLists, language: str) -> str:
    """Tell which entries have something in another language than the one to write in, or
    nothing."""
    names = [
        f"“{entry.name}”"
        for entries in lists.values()
        for entry in entries
        if any(stray_in(one, language) for one in (entry.description, entry.reason))
    ]
    if not names:
        return ""
    if len(names) > MOST_NAMED:
        names = [*names[:MOST_NAMED], f"and {len(names) - MOST_NAMED} more"]
    return IN_ITS_LANGUAGE.format(language=called(language), names=", ".join(names))
