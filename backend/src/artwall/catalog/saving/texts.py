"""What saving changes of the texts of an artwork, which it can have in every
language: a user goes before a source, and a source before the Curator."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Literal, get_args

from artwall.artworks.origins import CURATOR, USER, Origin, OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.text_languages import language_told
from artwall.artworks.texts import Text, Texts, with_shown, with_text
from artwall.artworks.work_texts import shown_of, texts_of, with_texts
from artwall.languages.offered import ENGLISH, NOT_KNOWN

TextField = Literal["title", "description"]
"""What a user can fill in with a text for each language."""
TEXT_FIELDS: tuple[TextField, ...] = get_args(TextField)


def edited(
    record: ArtworkRecord, part: TextField, value: str | None, found: Origin | None
) -> ArtworkRecord:
    """Return a work with what a user filled in for a detail, in the language in which
    the work shows here. Found has where the user took the value from, if anywhere.

    What stays as it shows is not saved, so that it can still be translated."""
    texts = texts_of(record, part)
    shown = shown_of(part, texts, record.shown_in)
    before = "" if shown is None else shown.text.text
    if not value:
        cleared = _cleared(part, texts, record.shown_in)
        return with_texts(record, part, cleared) if before else record
    if shown is None or value != before:
        origin = found or USER
        language = language_told(origin, record.shown_in)
        changed = with_shown(texts, record.shown_in, language, Text(value, origin))
        return with_texts(record, part, changed)
    if found is None:
        return record
    # The same words, that were found somewhere else.
    return with_texts(record, part, {**texts, shown.language: Text(value, found)})


def _cleared(part: TextField, texts: Texts, language: str) -> dict[str, Text]:
    """Return the texts after a user emptied the one that shows. It stays empty in this
    language, also for the Curator. One whose language is not known goes completely,
    because nobody can tell in which language it was meant to stay."""
    shown = shown_of(part, texts, language)
    if shown is not None and shown.language == NOT_KNOWN:
        texts = {one: text for one, text in texts.items() if one != NOT_KNOWN}
    return with_text(texts, language, Text("", USER))


def has_another_title(record: ArtworkRecord) -> bool:
    """Tell whether a title is left once a user empties the one that shows. The name of
    a file is none."""
    left = _cleared("title", texts_of(record, "title"), record.shown_in)
    return any(one.text and not one.from_name for one in left.values())


def is_users_text(record: ArtworkRecord, part: TextField) -> bool:
    """Tell whether a user typed or cleared a detail in any language."""
    return any(one.origin.type == "user" for one in texts_of(record, part).values())


def curated(
    record: ArtworkRecord,
    found: Mapping[OriginField, tuple[str | int, Origin]],
    language: str,
) -> ArtworkRecord:
    """Return a work with the texts among what the Curator found, none of which a user
    typed before. The language is the one that the Curator writes in.

    What the work has in other languages stays, but it is outdated when it is about
    another match."""
    is_same = _is_of_match(record, [origin for _, origin in found.values()])
    for part in TEXT_FIELDS:
        if part not in found:
            continue
        value, origin = found[part]
        told = language_told(origin, record.shown_in, curators=language)
        text = Text(str(value), origin)
        before = texts_of(record, part)
        texts = (
            with_text(before, told, text) if is_same else _replaced(before, told, text)
        )
        record = with_texts(record, part, texts)
    return record


def _is_of_match(record: ArtworkRecord, found: Iterable[Origin]) -> bool:
    """Tell whether a work has anything from the match that was found now. Its other
    texts can be from elsewhere, such as an article about the same work."""
    given = [
        *record.origins.fields.values(),
        *(
            one.origin
            for part in TEXT_FIELDS
            for one in texts_of(record, part).values()
        ),
    ]
    match = {(one.name, one.link) for one in found if one.name}
    return any((one.name, one.link) in match for one in given)


def _replaced(texts: Texts, language: str, text: Text) -> dict[str, Text]:
    """Return the texts with that of another match in its language.

    A text of an earlier one that goes before it in every language would hide it, so
    that goes: an English one, and any when the language of the new one is not
    known."""
    changed = with_text(texts, language, text)
    kept: dict[str, Text] = {}
    for one, other in changed.items():
        if one == language:
            kept[one] = other
        elif language != NOT_KNOWN and one != ENGLISH:
            is_from_file = other.origin.type == "file"
            kept[one] = other if is_from_file else replace(other, outdated=True)
    return kept


def with_notes(record: ArtworkRecord, notes: str, language: str) -> ArtworkRecord:
    """Return a work with what the Curator wrote about its latest run. Its notes in other
    languages are about an earlier one."""
    earlier = {
        one: replace(text, outdated=True)
        for one, text in texts_of(record, "notes").items()
        if one != language
    }
    texts = {**earlier, language: Text(notes, CURATOR)} if notes else earlier
    return with_texts(record, "notes", texts)
