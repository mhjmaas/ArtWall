"""The names of an entry in each language, and the sentences about what belongs there.

They are in entry_texts. What shows of them is in list_entries too, worked out for the
language of the catalog, so that whoever reads names needs no rule for that.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from artwall.artworks.origins import ARTWALL, Origin, origin_from, origin_text
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import StarterEntry
from artwall.catalog.language import shown_language
from artwall.languages.offered import ENGLISH, NOT_KNOWN
from artwall.languages.showing import language_to_show

Part = Literal["name", "sentence"]


@dataclass(frozen=True)
class Text:
    """A name or a sentence in one language."""

    text: str
    origin: Origin
    made_from: str | None = None
    """The language of the text that this is a translation of."""
    outdated: bool = False
    """The text that it was made from changed since."""


Texts = Mapping[str, Text]
"""By the codes of their languages."""


@dataclass(frozen=True)
class EntryTexts:
    """All texts of an entry. An empty sentence was cleared in that language."""

    names: dict[str, Text] = field(default_factory=dict)
    sentences: dict[str, Text] = field(default_factory=dict)

    def of(self, part: Part) -> dict[str, Text]:
        """Return the names or the sentences."""
        return self.names if part == "name" else self.sentences


def starter_texts(starter: StarterEntry, *, with_sentences: bool = True) -> EntryTexts:
    """Return what Artwall brings for a starter entry, translated from the English."""
    return EntryTexts(
        _brought(starter.names), _brought(starter.sentences) if with_sentences else {}
    )


def _brought(texts: Mapping[str, str]) -> dict[str, Text]:
    return {
        language: Text(text, ARTWALL, None if language == ENGLISH else ENGLISH)
        for language, text in texts.items()
    }


def text_to_show(texts: Texts, chosen: str) -> str:
    """Return the text that shows, which is empty without any."""
    language = language_to_show({one: text.text for one, text in texts.items()}, chosen)
    return "" if language is None else texts[language].text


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
    """Store texts in languages in which the entry has none yet."""
    connection.executemany(
        "INSERT INTO entry_texts (entry_id, part, language, text, name_key, origin,"
        " made_from, outdated) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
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
                origin_text(one.origin),
                one.made_from,
                one.outdated,
            )


def change_text(
    connection: sqlite3.Connection,
    entry_id: int,
    part: Part,
    language: str,
    text: Text,
) -> None:
    """Give an entry another text in a language. What was made from the earlier one is
    outdated then, unless a user typed it."""
    earlier = read_texts(connection, [entry_id]).get(entry_id, EntryTexts()).of(part)
    if language in earlier and earlier[language].text != text.text:
        connection.execute(
            "UPDATE entry_texts SET outdated = 1 WHERE entry_id = ? AND part = ?"
            " AND made_from = ? AND json_extract(origin, '$.type') != 'user'",
            (entry_id, part, language),
        )
    connection.execute(
        "DELETE FROM entry_texts WHERE entry_id = ? AND part = ? AND language = ?",
        (entry_id, part, language),
    )
    changed = EntryTexts()
    changed.of(part)[language] = text
    add_texts(connection, entry_id, changed)
    show_texts(connection, [entry_id])


def take_over(ours: Texts, theirs: Texts) -> dict[str, Text]:
    """Return what an entry takes over from one that goes on as it: only the texts in a
    language that it lacks.

    One whose language is not known says nothing about a language that it lacks, so that
    only goes to an entry without any text. A translation is outdated when it was made
    from another text than the entry has."""

    def is_outdated(text: Text) -> bool:
        source = text.made_from
        if source is None or text.outdated or text.origin.type == "user":
            return text.outdated
        return source in ours and ours[source].text != _text_in(theirs, source)

    return {
        language: replace(text, outdated=is_outdated(text))
        for language, text in theirs.items()
        if language not in ours and not (language == NOT_KNOWN and ours)
    }


def _text_in(texts: Texts, language: str) -> str | None:
    return texts[language].text if language in texts else None


def show_texts(
    connection: sqlite3.Connection, entry_ids: Iterable[int] | None = None
) -> None:
    """Work out again what shows of some entries, or of all, in the language of the
    catalog."""
    chosen = shown_language(connection)
    rows = []
    for entry_id, texts in read_texts(connection, entry_ids).items():
        name = text_to_show(texts.names, chosen)
        sentence = text_to_show(texts.sentences, chosen)
        rows.append((name, name_key(name), sentence, entry_id))
    connection.executemany(
        "UPDATE list_entries SET name = ?, name_key = ?, description = ? WHERE id = ?",
        rows,
    )
