"""What saving changes of the texts of an artwork, which it can have in every
language: a user goes before a source, and a source before the Curator."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import replace
from typing import Literal, get_args

from artwall.artworks.file_titles import with_titles
from artwall.artworks.origins import CURATOR, USER, Origin, OriginField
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
    with_texts,
)
from artwall.catalog.saving.another_match import has_a_users, is_another_match
from artwall.languages.offered import ENGLISH, NOT_KNOWN

TextField = Literal["title", "description"]
"""What a user can fill in with a text for each language."""
TEXT_FIELDS: tuple[TextField, ...] = get_args(TextField)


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


def with_match_by_hand(before: ArtworkRecord, record: ArtworkRecord) -> ArtworkRecord:
    """Return a work after a user took over another match from a source, with the texts
    of the earlier one in other languages as outdated. What the user left in the form
    says what the work is, so that stays, and so do translations of it. What a user typed
    or a file told is about no match."""
    for part in TEXT_FIELDS:
        earlier, texts = texts_of(before, part), texts_of(record, part)
        shown = shown_of(part, earlier, record.shown_in)
        changed = _with_earlier_outdated(earlier, texts, shown)
        if changed != texts:
            record = _with(record, part, changed)
    return record


def _with_earlier_outdated(
    earlier: Texts, texts: Texts, shown: Shown | None
) -> dict[str, Text]:
    left = shown.language if shown and texts.get(shown.language) == shown.text else None

    def is_of_earlier(language: str, text: Text) -> bool:
        is_given = text.origin.type not in ("user", "file")
        stays = left is not None and left in (language, text.made_from)
        return is_given and text == earlier.get(language) and not stays

    return {
        one: replace(text, outdated=True) if is_of_earlier(one, text) else text
        for one, text in texts.items()
    }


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
    *,
    asked: str,
    pages: Collection[str] = (),
) -> ArtworkRecord:
    """Return a work with the texts among what the Curator found, none of which a user
    typed before. The language is that of the description, when the Curator wrote one.
    Titles has those of the match in every language that its source marks, and pages
    where it was found to be the same work.

    After another match, everything else that the work has is outdated, but not what a
    user typed or a file told: it stays, and is about another work. In the language in
    which the Curator was asked to write, it goes when the new text came in another one,
    or it would hide that."""
    is_another = is_another_match(record, found, pages)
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
                texts = _without_earlier(texts, now.keys(), asked)
        elif is_another and not has_a_users(record, part):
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


def _of_earlier(text: Text) -> Text:
    """Return a text that is not about the match which a work has now."""
    return text if text.origin.type == "file" else replace(text, outdated=True)


def _without_earlier(
    texts: Texts, languages: Collection[str], asked: str
) -> dict[str, Text]:
    """Return the texts with those of another match in its languages.

    A text of an earlier one that goes before them would hide them, so that goes: an
    English one, that in the language that was asked for, and any when the language of
    the new one is not known.
    That of a file stays, because it is about no match, and nothing else has the words of
    a sidecar."""
    kept = {language: texts[language] for language in languages}
    for one, other in texts.items():
        hides = one in (ENGLISH, asked) or set(languages) == {NOT_KNOWN}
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
