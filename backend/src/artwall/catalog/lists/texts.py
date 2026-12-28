"""The names of an entry in each language, and the sentences about what belongs there.

They are in entry_texts. What shows of them is in list_entries too, worked out for the
language of the catalog, so that whoever reads names needs no rule for that.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Literal

from artwall.artworks.origins import ARTWALL, origin_from, origin_text
from artwall.artworks.search_text import name_key, search_line
from artwall.artworks.starter_lists import StarterEntry
from artwall.artworks.texts import Text, text_to_show
from artwall.catalog.texts.language import shown_language
from artwall.languages.offered import ENGLISH

Part = Literal["name", "sentence"]


@dataclass(frozen=True)
class EntryTexts:
    """All texts of an entry. An empty sentence was cleared in that language."""

    names: dict[str, Text] = field(default_factory=dict)
    sentences: dict[str, Text] = field(default_factory=dict)

    def of(self, part: Part) -> dict[str, Text]:
        """Return the names or the sentences."""
        return self.names if part == "name" else self.sentences


def starter_texts(starter: StarterEntry) -> EntryTexts:
    """Return what Artwall brings for a starter entry, translated from the English."""
    return EntryTexts(_brought(starter.names), _brought(starter.sentences))


def _brought(texts: Mapping[str, str]) -> dict[str, Text]:
    return {
        language: Text(text, ARTWALL, None if language == ENGLISH else ENGLISH)
        for language, text in texts.items()
    }


def read_texts(
    connection: sqlite3.Connection, entry_ids: Iterable[int] | None = None
) -> dict[int, EntryTexts]:
    """Return the texts of some entries by their IDs, or of all."""
    which, values = "", ()
    if entry_ids is not None:
        which = " WHERE entry_id IN (SELECT value FROM json_each(?))"
        values = (json.dumps(list(entry_ids)),)
    found: dict[int, EntryTexts] = {}
    for (
        entry_id,
        part,
        language,
        text,
        origin,
        made_from,
        outdated,
    ) in connection.execute(
        "SELECT entry_id, part, language, text, origin, made_from, outdated"
        f" FROM entry_texts{which}",
        values,
    ):
        found.setdefault(entry_id, EntryTexts()).of(part)[language] = Text(
            text, origin_from(origin), made_from, bool(outdated)
        )
    return found


def add_texts(connection: sqlite3.Connection, entry_id: int, texts: EntryTexts) -> None:
    """Store the texts of an entry that has none yet."""
    connection.executemany(
        "INSERT INTO entry_texts (entry_id, part, language, text, name_key,"
        " search_text, origin, made_from, outdated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        _rows(entry_id, texts),
    )


def _rows(entry_id: int, texts: EntryTexts) -> Iterator[tuple[object, ...]]:
    parts: tuple[Part, ...] = ("name", "sentence")
    for part in parts:
        for language, one in texts.of(part).items():
            yield (
                entry_id,
                part,
                language,
                one.text,
                name_key(one.text) if part == "name" else None,
                search_line(one.text) if part == "name" else None,
                origin_text(one.origin),
                one.made_from,
                one.outdated,
            )


def replace_texts(
    connection: sqlite3.Connection, entry_id: int, texts: EntryTexts
) -> None:
    """Give an entry these texts in place of all that it has, and work out what
    shows."""
    connection.execute("DELETE FROM entry_texts WHERE entry_id = ?", (entry_id,))
    add_texts(connection, entry_id, texts)
    show_texts(connection, [entry_id])


def show_texts(
    connection: sqlite3.Connection, entry_ids: Iterable[int] | None = None
) -> None:
    """Work out again what shows of some entries, or of all, in the language of the
    catalog."""
    chosen = shown_language(connection)
    if entry_ids is None:
        # One of a single name shows that in every language, as most artists do.
        entry_ids = [
            entry_id
            for (entry_id,) in connection.execute(
                "SELECT DISTINCT entry_id FROM entry_texts GROUP BY entry_id, part"
                " HAVING count(*) > 1"
            )
        ]
    rows = []
    for entry_id, texts in read_texts(connection, entry_ids).items():
        name = text_to_show(texts.names, chosen)
        sentence = text_to_show(texts.sentences, chosen)
        rows.append((name, name_key(name), sentence, entry_id))
    connection.executemany(
        "UPDATE list_entries SET name = ?, name_key = ?, description = ? WHERE id = ?",
        rows,
    )
