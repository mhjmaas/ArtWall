"""Settling the title and the artist's name of a work that is about to be saved, and
what the Curator still has to tell for that."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.artists.names import is_nobody
from artwall.artworks.artists.one_artist import is_users
from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.file_titles import titles_of_file
from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.curation import Curation, apply_curation
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.catalog.saving.settled import Settled
from artwall.curator.curating.matching.match import Match
from artwall.curator.curating.naming.elsewhere import (
    CalledElsewhere,
    artist_called,
    called_elsewhere,
)
from artwall.curator.curating.naming.titles import (
    GivenTitle,
    SettledTitle,
    settled_title,
)
from artwall.curator.curating.task_work import Work
from artwall.curator.workbench import Workbench
from artwall.curator.writing import told_language
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.quotation_marks import without_marks_around
from artwall.lookup.results.found_text import clean_line


@dataclass(frozen=True)
class GivenNames:
    """What the Curator said that a work and its artist are called."""

    title: str = ""
    title_language: str = ""
    """That of the title that the work has already, as a code or a name."""
    artist: str = ""


@dataclass(frozen=True)
class CalledIn:
    """What a work and its artist are called in a language, as far as that is
    settled."""

    settled: Settled = field(default_factory=Settled)
    title: SettledTitle = field(default_factory=SettledTitle)
    """What came of the title, with what is still open about it."""
    lacks_name_of: str = ""
    """The artist, when nothing tells what they are called in the language."""
    without_match: bool = False
    pages_read: tuple[str, ...] = ()
    """The pages of which every title was read for this."""

    @property
    def is_open(self) -> bool:
        """Whether that is worth a question of its own. The name of an artist alone is
        only without a match: a work whose match has its title is never held up."""
        lacks_artist = self.without_match and bool(self.lacks_name_of)
        return self.title.is_open or lacks_artist


async def settle_names(
    workbench: Workbench,
    work: Work,
    given: GivenNames,
    match: Match | None,
    curation: Curation,
) -> CalledIn:
    """Return what a work and its artist are called in the language of the task, once
    the details are saved."""
    if not work.is_looked_up:
        return CalledIn()
    known, stored = work.known, work.stored
    elsewhere = CalledElsewhere()
    if match is not None:
        elsewhere = await called_elsewhere(
            workbench, known.id, match.found, is_certain=not match.not_confirmed
        )
    after = apply_curation(known, curation, work.choices)
    title = settled_title(
        after,
        elsewhere.results,
        GivenTitle(
            without_marks_around(_line(given.title, "title")),
            told_language(given.title_language),
        ),
        workbench.language,
        again="details" in work.choices.again,
    )
    original = title.settled.original
    if original and original.origin == FILE and _hides_title(known, stored):
        # The user sees the title of a file that the Curator may not know.
        title = SettledTitle()
    if match is None and known.artist != stored.artist:
        name, artists = "", ()
    else:
        name, artists = await _artist_lacking(workbench, after, match, elsewhere)
    given_name = _line(given.artist, "artist") if name else ""
    if is_nobody(given_name):
        given_name = ""
    return CalledIn(
        replace(title.settled, artist_name=given_name, artists=artists),
        title,
        lacks_name_of="" if given_name else name,
        without_match=match is None,
        pages_read=elsewhere.pages_read,
    )


def _line(text: str, field: str) -> str:
    """Return a text of the Curator on one line, or nothing when it is too long to be
    what it should be."""
    line = clean_line(text)
    return line if len(line) <= MAX_LENGTHS[field] else ""


def _hides_title(known: ArtworkRecord, stored: ArtworkRecord) -> bool:
    return titles_of_file(known) != titles_of_file(stored)


async def _artist_lacking(
    workbench: Workbench,
    after: ArtworkRecord,
    match: Match | None,
    elsewhere: CalledElsewhere,
) -> tuple[str, tuple[ToldArtist, ...]]:
    """Return the artist of a work when nothing tells what they are called in the
    language, and what other sources than the match tell about them."""
    artist, language = after.artist, workbench.language
    if not artist or is_nobody(artist):
        return "", ()
    names = await run_in_threadpool(
        workbench.library.catalog.curators_art.names_of_artist, artist
    )
    told = [match.artist] if match and match.artist else []
    has_name = language in names and bool(names[language].text)
    if has_name or any(language in one.names for one in told):
        return "", ()
    others = elsewhere.artists
    if match is None:
        found = await artist_called(workbench, artist)
        others = (found,) if found else ()
    is_told = any(language in one.names for one in others)
    # What a user typed before Artwall kept languages goes on to show in each.
    is_typed = is_users(names.get(NOT_KNOWN))
    return "" if is_told or is_typed else artist, others
