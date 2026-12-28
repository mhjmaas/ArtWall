"""Whether another name that a user types for the artist of a work is of the same
artist, and what a yes to that changes.

Two artists who became one cannot be taken apart again. So a yes tells which artists the
user meant, and it only counts while the question about them is still the same.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Literal, NamedTuple

from artwall.artworks.artists.one_artist import names_after_yes, names_given, renamed
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import text_to_show
from artwall.catalog.lists.artists.stored import (
    StoredArtist,
    are_two,
    each_once,
    make_one,
    read_artist,
    store_artist,
)
from artwall.catalog.lists.ids import find_one
from artwall.core.text import tidy_name

QuestionKind = Literal["new-name", "two-artists", "own-name"]
"""The typed name is one that nobody has, that of another artist, or one that the artist
has already, such as in another language."""


class SameArtistChangedError(Exception):
    """The user said yes to a question that is another one by now, or none."""


@dataclass(frozen=True)
class SameArtist:
    """What a user says yes to: that a name is one of the same artist. It has all that
    they read about who that is, so that nobody who is called otherwise by now gets it."""

    kind: QuestionKind
    artist: int
    """The ID of the artist that the work has."""
    other: int | None
    """That of the artist who has the typed name, when they are to become one."""
    artist_name: str
    """What the artist of the work is called now, in the language of the form."""
    called: str
    """What the artist is called after a yes. That is not what was typed when the other
    artist, who has that name, shows another one."""


@dataclass(frozen=True)
class SameArtistQuestion:
    """What to ask about a name that a user typed."""

    answer: SameArtist
    """What a yes to it says."""
    other_works: int
    """The works on the wall by the artist of the work, without the work itself."""


class _Asked(NamedTuple):
    question: SameArtistQuestion
    artist: StoredArtist
    other: StoredArtist | None


def same_artist_question(
    connection: sqlite3.Connection, artwork_id: str, typed: str, language: str
) -> SameArtistQuestion | None:
    """Return the question about a name that is typed in this language for the artist of
    a work, which can be a missing one. There is none without an artist or a name, when
    the artist is called so already, or when Wikidata knows that they are two."""
    asked = _asked(connection, artwork_id, typed, language)
    return asked and asked.question


def _asked(
    connection: sqlite3.Connection, artwork_id: str, typed: str, language: str
) -> _Asked | None:
    key = name_key(typed)
    artist = _artist_of(connection, artwork_id)
    if not key or artist is None:
        return None
    name = text_to_show(artist.names, language)
    if key == name_key(name):
        return None
    kind: QuestionKind = "new-name"
    called, other = tidy_name(typed), None
    # As the name is understood when the work is saved: its own artist goes first.
    is_own = key == name_key(artist.shown)
    meant = None if is_own else find_one(connection, "artist", typed)
    if is_own or (meant and meant.id == artist.id):
        kind = "own-name"
    elif meant:
        kind = "two-artists"
        other = read_artist(connection, meant.id)
        if are_two(artist.wikidata_id, other.wikidata_id):
            return None
        called = text_to_show(other.names, language)
    [other_works] = connection.execute(
        "SELECT COUNT(*) FROM artworks WHERE artist_id = ? AND id != ?",
        (artist.id, artwork_id),
    ).fetchone()
    answer = SameArtist(kind, artist.id, other and other.id, name, called)
    question = SameArtistQuestion(answer, other_works)
    return _Asked(question, artist, other)


def _artist_of(connection: sqlite3.Connection, artwork_id: str) -> StoredArtist | None:
    row = connection.execute(
        "SELECT artist_id FROM artworks WHERE id = :id"
        " UNION ALL SELECT artist_id FROM missing_artworks WHERE id = :id",
        {"id": artwork_id},
    ).fetchone()
    if row is None or row["artist_id"] is None:
        return None
    return read_artist(connection, row["artist_id"])


class NowCalled(NamedTuple):
    """The artist of a work after a yes."""

    name: str
    """The one that shows in the language of the catalog."""
    one_now: tuple[str, ...] = ()
    """The names that showed of two who became one, the one that stays first."""


def say_same_artist(
    connection: sqlite3.Connection,
    artwork_id: str,
    typed: str,
    said: SameArtist,
    language: str,
) -> NowCalled:
    """Give the artist of a work the name that a user typed in this language, for all of
    their works, also missing ones, and for the saved searches; or let them go on as the
    other artist who has it. The work itself is saved by the caller.

    Raises SameArtistChangedError when the art changed so that this is not what the user
    said yes to. Nothing is left to do when it became so meanwhile."""
    asked = _asked(connection, artwork_id, typed, language)
    if asked is None:
        return _so_already(connection, artwork_id, typed, said, language)
    question, artist, other = asked
    if question.answer != said:
        raise SameArtistChangedError
    if other is None:
        names = renamed(artist.names, language, said.called)
        before = names_given(artist.names)
        now = store_artist(connection, artist.id, names, artist.wikidata_id, before)
        return NowCalled(now.shown)
    names = names_after_yes(other.names, artist.names, language)
    now = make_one(connection, other, artist, names)
    return NowCalled(now.shown, each_once([other.shown, artist.shown], now.shown))


def _so_already(
    connection: sqlite3.Connection,
    artwork_id: str,
    typed: str,
    said: SameArtist,
    language: str,
) -> NowCalled:
    artist = _artist_of(connection, artwork_id)
    if artist is None or name_key(text_to_show(artist.names, language)) != name_key(
        typed
    ):
        raise SameArtistChangedError
    [is_there] = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM list_entries WHERE id = ?)", (said.artist,)
    ).fetchone()
    became_other = artist.id == said.other and not is_there
    if artist.id != said.artist and not became_other:
        raise SameArtistChangedError
    return NowCalled(artist.shown)
