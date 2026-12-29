"""The title of a work in the language of the Curator, when its match has none in it.

A source goes first, then the title of the file, and the Curator chooses or translates.
What it gives is compared with every title that is known, so Artwall tells by itself
whether that is one of them, the original one, or a translation."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field

from artwall.artworks.file_titles import titles_of_file
from artwall.artworks.origins import CURATOR, FILE, Origin
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key, searchable
from artwall.artworks.texts import Text, Texts
from artwall.artworks.work_texts import texts_of
from artwall.catalog.saving.settled import Settled, is_open
from artwall.languages.offered import ENGLISH, NOT_KNOWN, OFFERED
from artwall.lookup.results.in_languages import title_language, titles_to_keep
from artwall.lookup.results.recent import FoundResult


@dataclass(frozen=True)
class KnownTitle:
    """A title that a source or the file gives."""

    text: str
    language: str
    origin: Origin


@dataclass(frozen=True)
class GivenTitle:
    """What the Curator said about the title, as plain text."""

    title: str = ""
    language: str = NOT_KNOWN
    """That of the title that the work has already."""


@dataclass(frozen=True)
class SettledTitle:
    """What came of settling the title of a work."""

    settled: Settled = field(default_factory=Settled)
    original: str = ""
    """The title that the work goes by."""
    lacks_title: bool = False
    """The work still has no title in the language."""
    lacks_language: bool = False
    """Nobody told which language the original is in."""
    known: tuple[KnownTitle, ...] = ()
    """The titles that the Curator can choose from."""

    @property
    def is_open(self) -> bool:
        """Whether the Curator still has something to tell."""
        return self.lacks_title or self.lacks_language


def settled_title(
    work: ArtworkRecord,
    results: Sequence[FoundResult],
    given: GivenTitle,
    language: str,
    *,
    again: bool,
) -> SettledTitle:
    """Return the titles that a work gets beside those that it has once its match is
    saved. The results are the same work, the match first. Again tells that what the
    Curator made before is to be made again."""
    titles = texts_of(work, "title")
    original = _original(titles, language)
    if original is None:
        return SettledTitle()
    place, goes_by = original
    if place == NOT_KNOWN and goes_by.origin.type == "user" and language == ENGLISH:
        # From before Artwall kept languages. It goes on to show, whatever it is in.
        return SettledTitle()
    found = _in_every_language(results, titles, goes_by)

    def settled_with(told: str, new: dict[str, Text]) -> Settled:
        # Every title in a known language would go before this one, also in English,
        # where it showed until now.
        has_others = new or any(one != NOT_KNOWN for one in titles)
        is_hidden = {place, told} == {NOT_KNOWN} and has_others
        if is_hidden and goes_by.origin != FILE and ENGLISH not in new:
            told = ENGLISH
        return Settled(goes_by, told, new)

    if not _lacks(titles, language, again=again) or language in found:
        return SettledTitle(settled_with(NOT_KNOWN, found), goes_by.text)
    known = tuple(_known(work, results))
    told = _language_of_original(goes_by, place, given, language)
    if told == language:
        return SettledTitle(settled_with(told, found), goes_by.text)
    title = _chosen(given.title, goes_by, known, language)
    if title is None:
        settled = settled_with(told, found)
    else:
        settled = settled_with(told, {**found, language: title})
    lacks = title is None, told == NOT_KNOWN
    return SettledTitle(settled, goes_by.text, *lacks, known)


def _original(titles: Texts, language: str) -> tuple[str, Text] | None:
    """Return the title that a work goes by, with its language: that of a user, then
    that of its match, and then that of its file, first the one in this language or in
    English. What the Curator made is none, and neither is the name of a file."""
    given = {
        one: text
        for one, text in titles.items()
        if text.text
        and not text.outdated
        and not text.from_name
        and text.origin.type != "curator"
    }

    def order(one: str) -> tuple[bool | str, ...]:
        origin = given[one].origin
        who = (origin.type != "user", origin == FILE)
        return *who, one != language, one != ENGLISH, one == NOT_KNOWN, one

    first = min(given, key=order, default=None)
    return None if first is None else (first, given[first])


def _lacks(titles: Texts, language: str, *, again: bool) -> bool:
    there = titles.get(language)
    if there is None or there.outdated:
        return True
    return again and is_open(titles, language)


def _in_every_language(
    results: Sequence[FoundResult], titles: Texts, original: Text
) -> dict[str, Text]:
    """Return the titles that the sources have in the languages in which the work can
    get one. When the title that the work goes by is from somebody else, such as a user,
    they count only when the sources have that one too: beside “My favourite Bosch”
    stands no “Tuin der lusten”."""
    if not any(_has(one, original) for one in results):
        return {}
    found: dict[str, Text] = {}
    for one in results:
        origin = one.origin_of("title")
        for language, title in titles_to_keep(one).items():
            if language in OFFERED and is_open(titles, language):
                found.setdefault(language, Text(title, origin))
    return found


def _has(result: FoundResult, title: Text) -> bool:
    if title.origin == result.origin_of("title"):
        return True
    keys = {searchable(one) for one in result.result.every_title}
    return searchable(title.text) in keys


def _known(work: ArtworkRecord, results: Sequence[FoundResult]) -> Iterator[KnownTitle]:
    """Return every title that the sources and the file have, each once."""
    seen: set[tuple[str, str]] = set()

    def once(text: str, language: str, origin: Origin) -> Iterator[KnownTitle]:
        if (key := (name_key(text), language)) not in seen:
            seen.add(key)
            yield KnownTitle(text, language, origin)

    for one in results:
        origin = one.origin_of("title")
        if one.result.title:
            yield from once(one.result.title, title_language(one), origin)
        for language, title in one.result.titles.items():
            yield from once(title, language, origin)
    for title in titles_of_file(work):
        yield from once(title.text, NOT_KNOWN, FILE)


def _language_of_original(
    original: Text, place: str, given: GivenTitle, language: str
) -> str:
    """Return the language of the title that the work goes by, as far as somebody
    told."""
    if place != NOT_KNOWN:
        return place
    is_same = not given.title or searchable(given.title) == searchable(original.text)
    if given.language == NOT_KNOWN:
        # The title in this language is the very same, so it is in it.
        return language if given.title and is_same else NOT_KNOWN
    # A model can tell the language of its own title instead.
    return given.language if is_same or given.language != language else NOT_KNOWN


def _chosen(
    title: str, original: Text, known: Sequence[KnownTitle], language: str
) -> Text | None:
    """Return the title that the Curator gave with who it is from, or None without
    one."""
    if not title:
        return None
    same = [one for one in known if searchable(one.text) == searchable(title)]
    is_original = searchable(title) == searchable(original.text)
    for one in sorted(same, key=lambda one: one.language != language):
        if one.language == language or not is_original:
            return Text(one.text, one.origin)
    origin = original.origin
    by_curator = (
        Origin("curator", origin.name, origin.link)
        if origin.type == "source"
        else CURATOR
    )
    if is_original:
        return Text(original.text, by_curator, kept=True)
    return Text(title, by_curator)
