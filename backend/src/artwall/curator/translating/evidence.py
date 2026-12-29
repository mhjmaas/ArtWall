"""What Artwall gives the Curator to translate a work: the texts, what the sources call
it, and the names that are known in the language already."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import NamedTuple

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.file_titles import titles_of_file
from artwall.artworks.made_again import PartOfWork, as_lacking
from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Text, Texts, is_missing, text_to_translate
from artwall.artworks.work_texts import texts_of
from artwall.catalog.store import Catalog
from artwall.catalog.translating.queue import Translating
from artwall.curator.curating.naming.titles import GivenTitle, SettledTitle
from artwall.curator.exceptions import NoArtworkError, ToolProblemError
from artwall.curator.task import Evidence, Shown
from artwall.curator.tools.art import picture_of
from artwall.curator.tools.pictures import UNREADABLE_ERRORS, small_copy
from artwall.curator.translating.fetching import OnceMore
from artwall.curator.translating.titles import TitleSearch, title_is_missing
from artwall.curator.translating.translation import Translation
from artwall.curator.workbench import Workbench
from artwall.curator.writing import called
from artwall.languages.offered import NOT_KNOWN

TEXTS = "What to translate, as JSON:"
USERS_PICTURE = "The picture of the user's work"
MOST_TITLES = 20
"""How many titles of the sources the model gets. Some works have a hundred."""


class WorkToTranslate(NamedTuple):
    """A work without what is made again of it, so that it is translated like the rest
    that is missing."""

    known: ArtworkRecord
    """As the Curator may know it."""
    stored: ArtworkRecord
    """As it is stored."""
    again: frozenset[PartOfWork]


def work_to_translate(catalog: Catalog, one: Translating) -> WorkToTranslate | None:
    """Return a work as it is now, or None when it is gone or no art any more."""
    known, stored = (
        catalog.curators_art.find(one.artwork_id),
        catalog.find(one.artwork_id),
    )
    if known is None or stored is None:
        return None
    again = catalog.translations.by_curator.to_make_again(one)
    return WorkToTranslate(
        as_lacking(known, one.language, again),
        as_lacking(stored, one.language, again),
        again,
    )


async def gathered(
    workbench: Workbench, one: Translating, translation: Translation, asked: OnceMore
) -> Evidence:
    """Return what the model needs for all that a work lacks now, or that is made again.
    With nothing for it to do, the task is over. Raises NoArtworkError when the work is
    gone or no art any more."""
    work = await run_in_threadpool(work_to_translate, workbench.library.catalog, one)
    if work is None:
        raise NoArtworkError(one.artwork_id)
    known, stored, translation.again = work
    workbench.artwork_id = known.id  # A scan can have given it another one since.
    workbench.tells_of([known], with_notes=True)
    # Telling the language of a long text takes a moment.
    await run_in_threadpool(translation.look_up, known, stored)
    settled = SettledTitle()
    lacks_title = is_missing(texts_of(stored, "title"), translation.language)
    if title_is_missing(known, stored, translation.language):
        found = await TitleSearch(workbench, known, asked).find()
        translation.results, translation.silent = found.results, found.silent
        settled = translation.settle(GivenTitle())
        translation.accept_title(settled)
    if lacks_title and not settled.original:
        # Only a hidden file tells it, or what the Curator made it from is gone.
        translation.hidden = (*translation.hidden, "title")
    if translation.is_done:
        workbench.is_over = True
        return Evidence("")
    names = await run_in_threadpool(_names, workbench, known, translation.language)
    told: dict[str, object] = {
        "work": {"artist": known.artist, "year": known.year, "style": known.style},
        "names": names,
        **_to_translate(translation, settled),
    }
    text = json.dumps(
        {name: one for name, one in told.items() if one}, ensure_ascii=False
    )
    pictures = ()
    if translation.title and not known.description and workbench.sees_pictures:
        pictures = await _picture(workbench, known.id)
    return Evidence(f"{TEXTS}\n{text}", pictures)


def _to_translate(translation: Translation, settled: SettledTitle) -> dict[str, object]:
    told: dict[str, object] = {}
    if translation.title:
        assert translation.known is not None  # There is a title to translate.
        titles = texts_of(translation.known, "title")
        original = text_to_translate(titles, translation.language)
        assert original is not None
        told["title"] = {
            **_text("title", *original),
            "titles_that_sources_have": _known_titles(translation.known, settled),
        }
    for part, text in translation.texts.items():
        told[part] = _text(part, *text)
    if translation.reasons:
        told["reasons"] = [
            {"number": number, "text": one.text, "language": called(one.language)}
            for number, one in translation.reasons.items()
        ]
    return told


def _text(part: str, language: str, text: Text) -> dict[str, object]:
    """Tell a text with its language, or that the model has to give that."""
    told: dict[str, object] = {"text": text.text}
    if language == NOT_KNOWN:
        told["also_give"] = f"{part}_language"
    else:
        told["language"] = called(language)
    return told | _by_user(text.origin.type)


def _known_titles(known: ArtworkRecord, settled: SettledTitle) -> list[dict[str, str]]:
    """Return what the sources and the file call the work, without the name of the file,
    which is none."""
    names = {one.text for one in titles_of_file(known) if one.from_name}
    return [
        {
            "title": one.text,
            **({} if one.language == NOT_KNOWN else {"language": called(one.language)}),
            "from": one.origin.name or "the user's file",
        }
        for one in settled.known[:MOST_TITLES]
        if one.origin != FILE or one.text not in names
    ]


def _by_user(origin: str) -> dict[str, str]:
    return {"written_by": "the user"} if origin == "user" else {}


def _names(workbench: Workbench, known: ArtworkRecord, language: str) -> dict[str, str]:
    """Return what the artist, the work, and its entries are called in a language, by
    their other names, where they are called something else."""
    catalog = workbench.library.catalog
    every = [texts_of(known, "title")]
    if known.artist:
        every.append(catalog.curators_art.names_of_artist(known.artist))
    every += catalog.translations.by_curator.names_of_entries(known.id)
    found: dict[str, str] = {}
    for texts in every:
        for name, translated in _renamed(texts, language):
            found.setdefault(name, translated)
    return found


def _renamed(texts: Texts, language: str) -> Iterator[tuple[str, str]]:
    own = texts.get(language)
    if own is None or not own.text or own.outdated:
        return
    for other, text in texts.items():
        # One whose language is not known can come from the name of a hidden file.
        if other not in (language, NOT_KNOWN) and text.text not in ("", own.text):
            yield text.text, own.text


async def _picture(workbench: Workbench, artwork_id: str) -> tuple[Shown, ...]:
    """Return the picture of the work, or nothing when it cannot be read."""
    try:
        _, thumbnail = await picture_of(workbench, artwork_id)
        copy = await run_in_threadpool(small_copy, thumbnail)
    except (ToolProblemError, *UNREADABLE_ERRORS):
        return ()
    return (Shown(USERS_PICTURE, copy),)
