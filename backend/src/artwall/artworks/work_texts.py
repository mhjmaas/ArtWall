"""The texts of a work in each language: which of them show, and changing them.

The rules for the texts of one thing are in texts.py. This is what is special about a
work: a title is never empty while there is one, and what shows is in the record."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal, NamedTuple, get_args

from artwall.artworks.origins import CURATOR, FILE, USER, Origin, OriginField
from artwall.artworks.record import ArtworkRecord, WorkPart
from artwall.artworks.sidecar import Sidecar
from artwall.artworks.text_languages import language_told
from artwall.artworks.texts import (
    Text,
    Texts,
    in_languages_of_sidecars,
    is_missing,
    language_shown,
)
from artwall.languages.offered import ENGLISH, NOT_KNOWN, OFFERED

WORK_PARTS: tuple[WorkPart, ...] = get_args(WorkPart)
_FIELDS: Mapping[WorkPart, str] = {
    "title": "title",
    "description": "description",
    "notes": "curators_notes",
}
_WITH_ORIGIN: tuple[Literal["title", "description"], ...] = ("title", "description")
"""The origin of these is with their texts. The notes are always the Curator's."""


class Shown(NamedTuple):
    """The text that shows, with its language. It can be empty: cleared there."""

    language: str
    text: Text


def shown_of(part: WorkPart, texts: Texts, chosen: str) -> Shown | None:
    """Return the text that shows of a detail, or None without any. Where a title was
    cleared, the next one shows."""
    if part == "title":
        texts = {language: one for language, one in texts.items() if one.text}
    language = language_shown(texts, chosen)
    return None if language is None else Shown(language, texts[language])


def texts_of(record: ArtworkRecord, part: WorkPart) -> Texts:
    """Return every text of a detail. A work that was just scanned only has values, and
    this tells which texts they are."""
    if part in record.texts:
        return record.texts[part]
    value: str | None = getattr(record, _FIELDS[part])
    given = record.origins.fields.get(part, FILE) if part != "notes" else CURATOR
    texts: dict[str, Text] = {}
    if value:
        is_name = part == "title" and record.title_from_name and given == FILE
        language = language_told(given, record.shown_in, curators=ENGLISH)
        texts[language] = Text(value, given, from_name=is_name)
    elif given == USER:
        texts[record.shown_in] = Text("", USER)
    return texts


def with_texts(record: ArtworkRecord, part: WorkPart, texts: Texts) -> ArtworkRecord:
    """Return a work with these texts of a detail, and with what shows of them."""
    every = {one: texts_of(record, one) for one in WORK_PARTS}
    return _showing(record, {**every, part: texts}, record.shown_in)


def showing_in(record: ArtworkRecord, language: str) -> ArtworkRecord:
    """Return a work with what shows of its texts in a language. The names of its
    entries stay in that of the catalog."""
    every = {one: texts_of(record, one) for one in WORK_PARTS}
    return _showing(record, every, language)


def with_title_of_file(
    record: ArtworkRecord, title: str, *, is_name: bool
) -> ArtworkRecord:
    """Return a work with what its file tells now as its title, below those in a
    language. Without words, its file tells none."""
    titles = {
        language: one
        for language, one in texts_of(record, "title").items()
        if language != NOT_KNOWN
    }
    if title:
        titles[NOT_KNOWN] = Text(title, FILE, from_name=is_name)
    return with_texts(record, "title", titles)


def with_languages_of_sidecars(
    record: ArtworkRecord, sidecars: Sequence[Sidecar]
) -> ArtworkRecord:
    """Return a work with its texts from a file in the languages that sidecars tell. Only
    the same words count: a sidecar can say something else by now than when the work was
    new, and what the picture tells has no language."""
    for part in _WITH_ORIGIN:

        def languages_of(text: str, field: str = part) -> list[str]:
            return [one.language for one in sidecars if getattr(one, field) == text]

        texts = texts_of(record, part)
        told = in_languages_of_sidecars(texts, languages_of)
        if told != texts:
            record = with_texts(record, part, told)
    return record


def texts_that_count(record: ArtworkRecord, part: WorkPart) -> dict[str, Text]:
    """Return the texts of a detail that say something about the work now, in the
    languages that Artwall offers, and in any case the one that shows."""
    texts = texts_of(record, part)
    shown = shown_of(part, texts, record.shown_in)
    return {
        language: text
        for language, text in texts.items()
        if text.text
        and (
            (shown is not None and language == shown.language)
            or (language in OFFERED and not text.outdated and not text.from_name)
        )
    }


def texts_to_bring(record: ArtworkRecord, part: WorkPart) -> dict[str, Text]:
    """Return the texts that another work gets when a user takes the one that shows, if
    any does. An outdated one stays so. What one was made from is not told when that
    stays behind."""
    shown = shown_of(part, texts_of(record, part), record.shown_in)
    if shown is None or not shown.text.text:
        return {}
    brought = texts_that_count(record, part)
    return {
        language: replace(
            text,
            # The user takes it as the title.
            from_name=False,
            made_from=text.made_from if text.made_from in brought else None,
        )
        for language, text in brought.items()
    }


def told_by_file(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether a work still has what its file told of a detail, for which nobody
    filled in another one. The title of the file stays below others."""
    if name != "title":
        return name not in record.origins.fields
    title = texts_of(record, "title").get(NOT_KNOWN)
    return title is not None and title.origin == FILE


def values_of(
    record: ArtworkRecord, name: OriginField
) -> list[tuple[str | int | None, Origin]]:
    """Return everything that a work has of a detail, with who gave it: its texts in
    every language, or its one value. An empty one was cleared, when a user gave it."""
    if name == "title" or name == "description":
        return [(one.text, one.origin) for one in texts_of(record, name).values()]
    return [(getattr(record, name), record.origins.fields.get(name, FILE))]


def lacks(record: ArtworkRecord, part: WorkPart) -> bool:
    """Tell whether a detail of a work is missing in the language that it shows in.
    Only art is translated."""
    return record.kind == "art" and is_missing(texts_of(record, part), record.shown_in)


def _showing(
    record: ArtworkRecord, texts: Mapping[WorkPart, Texts], language: str
) -> ArtworkRecord:
    shown = {part: shown_of(part, texts[part], language) for part in WORK_PARTS}
    values: dict[str, Any] = {
        _FIELDS[part]: None if one is None else one.text.text or None
        for part, one in shown.items()
    }
    fields = {
        name: origin
        for name, origin in record.origins.fields.items()
        if name not in _WITH_ORIGIN
    }
    for part in _WITH_ORIGIN:
        origin = _origin_of(texts[part], shown[part], language)
        if origin is not None and origin != FILE:
            fields[part] = origin
    title = shown["title"]
    return replace(
        record,
        **{**values, "title": values["title"] or ""},
        origins=replace(record.origins, fields=fields),
        title_from_name=title is not None and title.text.from_name,
        title_language=NOT_KNOWN if title is None else title.language,
        texts=texts,
        shown_in=language,
    )


def _origin_of(texts: Texts, shown: Shown | None, language: str) -> Origin | None:
    """Return who gave what shows. A work without a title is called after its file, and
    when a user wanted that by clearing the title, it is the user's."""
    own = texts.get(language)
    if own is not None and not own.text and (shown is None or shown.text.from_name):
        return own.origin
    return None if shown is None else shown.text.origin
