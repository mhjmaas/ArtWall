"""What saving changes of the texts of an artwork, which it can have in every
language: a user goes before a source, and a source before the Curator."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import replace
from typing import Literal, get_args

from artwall.artworks.file_titles import with_titles
from artwall.artworks.origins import CURATOR, USER, Origin, OriginField, is_a_source
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.text_languages import language_told
from artwall.artworks.texts import (
    Text,
    Texts,
    language_shown,
    with_language_told,
    with_shown,
    with_text,
)
from artwall.artworks.work_texts import (
    Shown,
    shown_of,
    texts_of,
    values_of,
    with_texts,
)
from artwall.languages.offered import ENGLISH, NOT_KNOWN

TextField = Literal["title", "description"]
"""What a user can fill in with a text for each language."""
TEXT_FIELDS: tuple[TextField, ...] = get_args(TextField)
_Work = tuple[str | None, str | None]
"""A work in a source: the name of that, and the link."""
_OF_THE_MATCH: tuple[OriginField, ...] = ("title", "artist")


def edited(
    record: ArtworkRecord,
    part: TextField,
    value: str | None,
) -> ArtworkRecord:
    """Return a work with what a user typed for a detail, in the language in which the
    work shows here.

    What stays as it shows is not saved, so that it can still be translated."""
    texts = texts_of(record, part)
    shown = shown_of(part, texts, record.shown_in)
    before = "" if shown is None else shown.text.text
    if not value:
        cleared = _cleared(part, texts, record.shown_in)
        return with_texts(record, part, cleared) if before else record
    if value == before:
        return record
    typed = with_text(texts, record.shown_in, Text(value, USER))
    return _with(record, part, typed)


def with_found(record: ArtworkRecord, part: TextField, found: Texts) -> ArtworkRecord:
    """Return a work with the texts that a user took from a source or another work, in
    every language that it has. The one of those that shows in the language in which the
    work shows here is what the form showed, so that shows from now on.

    They replace what is there in their languages, but not what a user typed or cleared
    in another one than that of the form."""
    showed = language_shown(found, record.shown_in)
    if showed is None:
        return record
    language = showed
    texts = texts_of(record, part)
    shown = shown_of(part, texts, record.shown_in)
    words = found[showed]
    if shown is not None and shown.text.text == words.text:
        # The same words can tell the language of those that are here, or the other way
        # around. When both are known, they are texts in two languages.
        if shown.language == NOT_KNOWN != language:
            texts = with_language_told(texts, language)
        elif language == NOT_KNOWN:
            language = shown.language
    others = {
        one: text
        for one, text in found.items()
        if one not in (language, showed) and not _is_a_users(texts.get(one))
    }
    for one, text in others.items():
        texts = with_text(texts, one, text)
    changed = with_shown(texts, record.shown_in, language, words)
    # They came together, so none of them is outdated by another.
    return _with(record, part, {**changed, **others})


def _is_a_users(text: Text | None) -> bool:
    return text is not None and text.origin.type == "user"


def _cleared(part: TextField, texts: Texts, language: str) -> dict[str, Text]:
    """Return the texts after a user emptied the one that shows. It stays empty in this
    language, also for the Curator. One whose language is not known goes completely,
    because nobody can tell in which language it was meant to stay."""
    shown = shown_of(part, texts, language)
    known = {one: text for one, text in texts.items() if one != NOT_KNOWN}
    if shown is not None and shown.language == NOT_KNOWN:
        texts = known
    elif language == ENGLISH:
        # It is from when Artwall was only in English, so what a user typed over it since
        # is a correction, and the wrong text does not come back, nor after a switch. In
        # another language that is a translation, and the original shows again.
        others = [one for one, text in known.items() if text.text and one != language]
        texts = texts if others else known
    return with_text(texts, language, Text("", USER))


def next_title(record: ArtworkRecord) -> Shown | None:
    """Return the title that shows once a user empties the one that does, or None when
    that is the only one. The name of a file is none."""
    left = _cleared("title", texts_of(record, "title"), record.shown_in)
    shown = shown_of("title", left, record.shown_in)
    return None if shown is None or shown.text.from_name else shown


def curated(
    record: ArtworkRecord,
    found: Mapping[OriginField, tuple[str | int, Origin]],
    language: str,
    titles: Mapping[str, str] | None = None,
) -> ArtworkRecord:
    """Return a work with the texts among what the Curator found, none of which a user
    typed before. The language is that of the description, when the Curator wrote one.
    Titles has those of the match in every language that its source marks.

    After another match, everything else that the work has is outdated, but not what a
    user typed or a file told: it stays, and is about another work."""
    is_another = _is_another_match(record, found)
    for part in TEXT_FIELDS:
        texts = texts_of(record, part)
        if part in found:
            value, origin = found[part]
            told = language_told(origin, record.shown_in, curators=language)
            now = (titles if part == "title" else None) or {told: str(value)}
            for one, text in now.items():
                if one != NOT_KNOWN or not _has_already(texts, text, origin):
                    texts = with_text(texts, one, Text(text, origin))
            if is_another:
                texts = _without_earlier(texts, now.keys())
        elif is_another and not _has_a_users(record, part):
            texts = {one: _of_earlier(text) for one, text in texts.items()}
        record = _with(record, part, texts, comes_back=is_another)
    return record


def _with(
    record: ArtworkRecord, part: TextField, texts: Texts, *, comes_back: bool = False
) -> ArtworkRecord:
    """Return a work with new texts of a detail. What its file gives as title is kept
    apart, and comes back once told so."""
    if part == "title":
        return with_titles(record, texts, comes_back=comes_back)
    return with_texts(record, part, texts)


def _has_already(texts: Texts, text: str, origin: Origin) -> bool:
    """Tell whether a source gave the same words before, in a language that is known."""
    return any(
        (one.text, one.origin) == (text, origin)
        for language, one in texts.items()
        if language != NOT_KNOWN
    )


def _is_another_match(
    record: ArtworkRecord, found: Mapping[OriginField, tuple[str | int, Origin]]
) -> bool:
    """Tell whether what was found is about another match than what the work has.

    The title and the artist tell, because they come from the match itself. A year or a
    description can be from elsewhere, such as an article about both. While one of the
    two stays from an earlier match, the work still has that one."""
    before: set[_Work] = set()
    for name in _OF_THE_MATCH:
        if _has_a_users(record, name):
            continue
        given = _works_of(_current_origins(record, name))
        if given and name not in found:
            return False
        before |= given
    now = _works_of(found[name][1] for name in _OF_THE_MATCH if name in found)
    return bool(now) and now.isdisjoint(before)


def _current_origins(record: ArtworkRecord, name: OriginField) -> list[Origin]:
    """Return who gave what a work has of a detail, without what is outdated."""
    if name == "title":
        titles = texts_of(record, name).values()
        return [one.origin for one in titles if not one.outdated]
    return [origin for _, origin in values_of(record, name)]


def _works_of(origins: Iterable[Origin]) -> set[_Work]:
    """Return the works in sources that these origins name."""
    return {(one.name, one.link) for one in origins if is_a_source(one)}


def _has_a_users(record: ArtworkRecord, name: OriginField) -> bool:
    return any(origin.type == "user" for _, origin in values_of(record, name))


def _of_earlier(text: Text) -> Text:
    """Return a text that is not about the match which a work has now."""
    return text if text.origin.type == "file" else replace(text, outdated=True)


def _without_earlier(texts: Texts, languages: Collection[str]) -> dict[str, Text]:
    """Return the texts with those of another match in its languages.

    A text of an earlier one that goes before them in every language would hide them, so
    that goes: an English one, and any when the language of the new one is not known.
    That of a file stays, because it is about no match, and nothing else has the words of
    a sidecar."""
    kept = {language: texts[language] for language in languages}
    for one, other in texts.items():
        hides = one == ENGLISH or set(languages) == {NOT_KNOWN}
        if one not in kept and (other.origin.type == "file" or not hides):
            kept[one] = _of_earlier(other)
    return kept


def with_notes(
    record: ArtworkRecord, notes: str, language: str, asked: str
) -> ArtworkRecord:
    """Return a work with what the Curator wrote about its latest run. Its notes in other
    languages are about an earlier one. Those in the language that the Curator was asked
    to write in go when the new ones came in another, or they would hide them."""
    earlier = {
        one: replace(text, outdated=True)
        for one, text in texts_of(record, "notes").items()
        if one not in (language, asked)
    }
    texts = {**earlier, language: Text(notes, CURATOR)} if notes else earlier
    return with_texts(record, "notes", texts)
