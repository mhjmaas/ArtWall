"""Keeping what the Curator translated of a work, in the caller's transaction.

What the work is then decides: what a user typed or cleared meanwhile stays, and a
translation of a text that is another one by now is left out."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field, replace
from typing import Literal

from artwall.artworks.made_again import PartOfWork, as_lacking
from artwall.artworks.origins import CURATOR, Origin, is_a_source
from artwall.artworks.reasons import Reason
from artwall.artworks.texts import Text, Texts, with_language_told, with_text
from artwall.artworks.work_reasons import Where, reasons_of, with_reason_at
from artwall.artworks.work_texts import texts_of, with_texts
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.settled import Settled, with_settled_titles
from artwall.languages.offered import NOT_KNOWN

LongPart = Literal["description", "notes"]


@dataclass(frozen=True)
class TranslatedText:
    """A description or notes in another language."""

    original: Text
    """The text that was translated, as it was then."""
    made_from: str
    """Its language, which the Curator can have told."""
    text: str | None
    """The translation, or None when the original is in the language itself."""


@dataclass(frozen=True)
class TranslatedReason:
    """A short reason in another language."""

    original: Reason
    """As it was then."""
    text: str


@dataclass(frozen=True)
class Translated:
    """What came of translating a work."""

    title: Settled = field(default_factory=Settled)
    texts: dict[LongPart, TranslatedText] = field(default_factory=dict)
    reasons: dict[Where, TranslatedReason] = field(default_factory=dict)
    again: frozenset[PartOfWork] = frozenset()
    """The parts of the work of which the Curator's own translation gives way."""


@dataclass(frozen=True)
class SavedTranslation:
    """What came of keeping that."""

    is_there: bool = True
    """The work is still art that was curated."""
    changed: bool = False
    made: frozenset[PartOfWork] = frozenset()
    """The parts that were made again, also in the same words."""
    has_moved_on: bool = False
    """Something that was translated is another text by now, so what the work lacks has
    to be looked up again."""


def keep_translated(
    connection: sqlite3.Connection, work: int, language: str, translated: Translated
) -> SavedTranslation:
    """Save the translations of a work, by its number, each beside its original. Nothing
    else about the work changes."""
    row = connection.execute(
        "SELECT * FROM artworks WHERE number = ? AND kind = 'art'"
        " AND curation_status != 'not-curated'",
        (work,),
    ).fetchone()
    if row is None:
        return SavedTranslation(is_there=False)
    before = detailed_record(connection, row)
    # With what is made again as if it were missing. What a user typed since stays.
    lacking = as_lacking(before, language, translated.again)
    made = set()
    record = with_settled_titles(before, translated.title)
    original = translated.title.original
    has_moved_on = original is not None and original not in (
        texts_of(before, "title").values()
    )
    if not has_moved_on and language in translated.title.titles:
        made.add("title")
    for part, text in translated.texts.items():
        texts = _with_translation(texts_of(lacking, part), language, text)
        if texts is None:
            has_moved_on = True
            continue
        made.add(part)
        if texts != texts_of(record, part):
            record = with_texts(record, part, texts)
    reasons = reasons_of(lacking)
    for where, one in translated.reasons.items():
        if reasons.get(where) != one.original:
            has_moved_on = True
        elif language not in one.original:
            reason = {**one.original, language: one.text}
            record = with_reason_at(record, where, reason)
    if reasons.keys() <= translated.reasons.keys():
        made.add("reasons")
    changed = record != before
    if changed:
        update_record(connection, record)
    return SavedTranslation(
        changed=changed, made=translated.again & made, has_moved_on=has_moved_on
    )


def _with_translation(
    texts: Texts, language: str, translated: TranslatedText
) -> dict[str, Text] | None:
    """Return the texts with a translation where there is none, or only an outdated one.
    None when its original is not there any more."""
    place = next(
        (one for one, text in texts.items() if text == translated.original), None
    )
    if place is None:
        return None
    changed = dict(texts)
    if place == NOT_KNOWN != translated.made_from:
        changed = with_language_told(changed, translated.made_from)
        place = NOT_KNOWN if NOT_KNOWN in changed else translated.made_from
    there = changed.get(language)
    is_open = there is None or (there.outdated and there.origin.type != "user")
    if translated.text is None or not is_open:
        return changed
    origin = _origin_of_translation(translated.original.origin)
    text = Text(translated.text, origin, made_from=place)
    return with_text(changed, language, text)


def _origin_of_translation(original: Origin) -> Origin:
    """Return who gave a translation: the Curator, from the source of the original if it
    has one."""
    if not is_a_source(original):
        return CURATOR
    return replace(original, type="curator")
