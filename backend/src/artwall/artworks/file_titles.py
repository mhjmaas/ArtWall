"""The title that the file of a work gives, in its name, in a sidecar, or in the
picture.

It is one of the titles of the work, below or beside those of others. Where another one
takes its place in a language, it is kept apart: it goes on to tell which work it is,
and shows again once nothing stands in its place."""

from __future__ import annotations

from collections.abc import Sequence

from artwall.artworks.origins import CURATOR, FILE, OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.sidecar import Sidecar
from artwall.artworks.texts import Text, Texts, in_languages_of_sidecars
from artwall.artworks.work_texts import texts_of, with_texts
from artwall.languages.offered import NOT_KNOWN


def titles_of_file(record: ArtworkRecord) -> list[Text]:
    """Return what the file gives as title, whether it can show or is kept apart."""
    every = (*texts_of(record, "title").values(), *_apart(record).values())
    return [one for one in every if one.origin == FILE and one.text]


def titles_given(record: ArtworkRecord) -> list[str]:
    """Return the titles that a source or a user gave, in any language, the one that
    shows first. Those of the file are apart, one of an earlier match is about another
    work, and what only the Curator made nobody gave."""
    given = [
        one.text
        for one in texts_of(record, "title").values()
        if one.text and one.origin.type not in ("file", "curator") and not one.outdated
    ]
    return sorted(dict.fromkeys(given), key=lambda text: text != record.title)


def titles_by_curator(record: ArtworkRecord) -> list[str]:
    """Return the titles that only the Curator made, also one from before that the name
    of the file still has."""
    every = (*texts_of(record, "title").values(), *_apart(record).values())
    return [one.text for one in every if one.origin.type == "curator" and not one.kept]


def with_titles(record: ArtworkRecord, titles: Texts) -> ArtworkRecord:
    """Return a work with these titles in place of those that it has. What its file
    gives stays: among them where they leave room for it, also in place of a title of an
    earlier match, and otherwise apart."""
    there = {one.text for one in titles.values() if one.origin == FILE}
    of_file = {
        language: one
        for language, one in texts_of(record, "title").items()
        if one.origin == FILE and one.text not in there
    }
    apart = {
        language: one
        for language, one in _apart(record).items()
        if one.origin != FILE or one.text not in there
    }
    back = {
        language: one
        for language, one in {**apart, **of_file}.items()
        if one.origin == FILE and (language not in titles or titles[language].outdated)
    }
    left = {
        language: one
        for language, one in {**of_file, **apart}.items()
        if language not in back
    }
    return _with(record, {**titles, **back}, left)


def with_name_by_curator(record: ArtworkRecord) -> ArtworkRecord:
    """Return a work whose file Artwall just named after the title that shows. When that
    is one that only the Curator made, it is noted, or the name of the file would count
    as a title that somebody gave."""
    shown = texts_of(record, "title").get(record.title_language)
    if shown is None or shown.origin.type != "curator" or shown.kept:
        return record
    noted = {record.title_language: Text(shown.text, CURATOR)}
    return with_texts(record, "file-title", {**_apart(record), **noted})


def with_title_of_file(
    record: ArtworkRecord, title: str, *, is_name: bool
) -> ArtworkRecord:
    """Return a work with what its file tells now as its title, in place of what it told
    before, below those in a language. Without words, its file tells none. What the
    Curator made of the earlier one goes with it."""
    titles = {
        language: one
        for language, one in texts_of(record, "title").items()
        if one.origin not in (FILE, CURATOR)
    }
    apart = {
        language: one for language, one in _apart(record).items() if one.origin != FILE
    }
    if title:
        place = apart if NOT_KNOWN in titles else titles
        place[NOT_KNOWN] = Text(title, FILE, from_name=is_name)
    return _with(record, titles, apart)


def told_by_file(record: ArtworkRecord, name: OriginField) -> bool:
    """Tell whether a work still has what its file told of a detail, for which nobody
    filled in another one. The title of the file stays beside others."""
    if name != "title":
        return name not in record.origins.fields
    return bool(titles_of_file(record))


def with_languages_of_sidecars(
    record: ArtworkRecord, sidecars: Sequence[Sidecar]
) -> ArtworkRecord:
    """Return a work with its texts from a file in the languages that sidecars tell.
    Only the same words count: a sidecar can say something else by now than when the
    work was new, and what the picture tells has no language."""

    def told(texts: Texts, field: str) -> dict[str, Text]:
        return in_languages_of_sidecars(
            texts,
            lambda text: [
                one.language for one in sidecars if getattr(one, field) == text
            ],
        )

    descriptions = texts_of(record, "description")
    if (now := told(descriptions, "description")) != descriptions:
        record = with_texts(record, "description", now)
    titles, apart = texts_of(record, "title"), _apart(record)
    now, now_apart = told(titles, "title"), told(apart, "title")
    if (now, now_apart) == (titles, apart):
        return record
    return with_titles(_with(record, now, now_apart), now)


def _apart(record: ArtworkRecord) -> Texts:
    return texts_of(record, "file-title")


def _with(record: ArtworkRecord, titles: Texts, apart: Texts) -> ArtworkRecord:
    return with_texts(with_texts(record, "title", titles), "file-title", apart)
