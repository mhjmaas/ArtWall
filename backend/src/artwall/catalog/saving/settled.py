"""What a work is called in the languages that its match says nothing about: titles that
were settled beside those of the match."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.file_titles import with_titles
from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Text, Texts, with_language_told, with_text
from artwall.artworks.work_texts import texts_of
from artwall.languages.offered import NOT_KNOWN


@dataclass(frozen=True)
class Settled:
    """The title and the name of the artist in languages in which the work lacks
    them."""

    original: Text | None = None
    """The title that the work goes by, for which the others were settled."""
    language_told: str = NOT_KNOWN
    """The language of that one, when nobody knew it before."""
    titles: Mapping[str, Text] = field(default_factory=dict)
    """The new ones, by language."""
    artist_name: str = ""
    """What the Curator calls the artist in the language that it was asked for."""
    artists: tuple[ToldArtist, ...] = ()
    """What sources tell about the artist, beside that of the match."""


def with_settled_titles(record: ArtworkRecord, settled: Settled) -> ArtworkRecord:
    """Return a work with the titles that were settled for it, where it still lacks
    them. Nothing changes when the title that they were settled for is another one by
    now, and what a user cleared in a language stays empty."""
    titles = dict(texts_of(record, "title"))
    original = settled.original
    place = next((one for one, text in titles.items() if text == original), None)
    if original is None or place is None:
        return record
    if place == NOT_KNOWN != settled.language_told:
        titles = with_language_told(titles, settled.language_told)
        place = next(one for one, text in titles.items() if text.text == original.text)
    for language, title in settled.titles.items():
        if is_open(titles, language):
            titles = _with_title(titles, language, title, place)
    if titles == texts_of(record, "title"):
        return record
    return with_titles(record, titles)


def is_open(titles: Texts, language: str) -> bool:
    """Tell whether a work can get another title in a language: it has none there, or
    one of an earlier match, or what only the Curator made."""
    there = titles.get(language)
    return there is None or there.outdated or there.origin.type == "curator"


def _with_title(
    titles: Texts, language: str, title: Text, made_from: str
) -> dict[str, Text]:
    if title.origin.type == "curator":
        return with_text(titles, language, replace(title, made_from=made_from))
    unknown = titles.get(NOT_KNOWN)
    if title.origin == FILE and unknown and unknown.text == title.text:
        # The title of the file turned out to be in this language.
        rest = {one: text for one, text in titles.items() if one != language}
        titles = with_language_told(rest, language)
    return with_text(titles, language, title)
