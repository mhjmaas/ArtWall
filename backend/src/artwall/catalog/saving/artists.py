"""The artists of the artworks: finding those with a name like another one, and which
spelling of a name the Curator goes on with."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from artwall.artworks.alike_artists import AlikeArtists
from artwall.artworks.artist_names import NUMBERS, written_out
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import Curation
from artwall.catalog.saving.what_stays import why_it_stays

_SHOUTED = 4
"""From how many letters a word in capitals is no initials, such as those of JMW
Turner."""
_FILES_IN_ART_FOLDERS = (
    "SELECT relative_path FROM artwork_files WHERE artwork_id = artworks.id"
    " AND missing = 0 AND mark = 'art'"
)


@dataclass(frozen=True)
class KnownArtist:
    """An artist's name, with how many works of art have it: one spelling of it, or the
    best one for all works of the artist."""

    name: str
    works: int
    by_user: bool = False
    """A user filled it in."""
    only_in_file_names: bool = False
    """Nothing but the names of files tells it, which are often wrong."""


def read_alike_artists(connection: sqlite3.Connection) -> AlikeArtists:
    """Return the artists of all artworks to search in, the most used first. Spellings
    that only differ in letter case are one, not in capitals when there is another."""
    spellings: dict[str, str] = {}
    for (name,) in connection.execute(
        "SELECT artist FROM artworks WHERE artist IS NOT NULL"
        " GROUP BY artist ORDER BY COUNT(*) DESC, artist"
    ):
        key = name_key(name)
        if key not in spellings or (
            _is_shouted(spellings[key]) and not _is_shouted(name)
        ):
            spellings[key] = name
    return AlikeArtists(spellings.values())


class KnownArtists:
    """The artists of the user's art, by how their names are written."""

    def __init__(self, known: Iterable[KnownArtist]) -> None:
        """Take every spelling of their names, the most used first."""
        self._spellings: dict[tuple[str, ...], list[KnownArtist]] = {}
        for one in known:
            if written := written_out(one.name):
                self._spellings.setdefault(written, []).append(one)

    def spelling_of(self, name: str) -> str | None:
        """Return how the art spells a name that it has already, or None when it does
        not have it. That is the same name in other capitals, without accents, or turned
        around.

        A spelling of the user goes first, and then the most used one, but one in
        capitals only when there is no other. Names of files count least, so what a
        source tells goes before those."""
        same = self._spellings.get(written_out(name), [])
        if all(one.only_in_file_names for one in same):
            return None
        best = _best_of(same).name
        return name if _is_shouted(best) and not _is_shouted(name) else best

    def like(self, name: str) -> list[KnownArtist]:
        """Return the artists that can be the one with this name, the most alike first
        and each in one spelling. None when the art has the name itself."""
        if self.spelling_of(name) is not None:
            return []
        own = written_out(name)
        by_first_spelling = {
            same[0].name: same
            for written, same in self._spellings.items()
            if written != own
        }
        return [
            _together(by_first_spelling[alike])
            for alike in AlikeArtists(by_first_spelling).like(name)
        ]


def read_known_artists(connection: sqlite3.Connection, without: str) -> KnownArtists:
    """Return the artists of the art but for one work.

    Of names that were only read from the names of files, the Curator may only know those
    in folders that count as art."""
    return KnownArtists(
        KnownArtist(name, works, bool(by_user), bool(only_in_file_names))
        for name, works, by_user, only_in_file_names in connection.execute(
            "SELECT artist, COUNT(*), MAX(origin IS 'user'),"
            " MIN(origin IS NULL AND read_from IS NOT NULL) FROM ("
            "SELECT artist, json_extract(origins, '$.fields.artist.type') AS origin,"
            " json_extract(names_read, '$.artist') AS read_from,"
            " id FROM artworks"
            " WHERE kind = 'art' AND artist IS NOT NULL AND id != ?) AS artworks"
            " WHERE origin IS NOT NULL OR read_from IS NULL"
            f" OR read_from IN ({_FILES_IN_ART_FOLDERS})"
            " GROUP BY artist ORDER BY COUNT(*) DESC, artist",
            (without,),
        )
    )


def with_known_artist(
    connection: sqlite3.Connection,
    curation: Curation,
    record: ArtworkRecord,
    choices: Choices,
) -> Curation:
    """Return what the Curator found for a work with the artist spelled as the rest of
    the art has it. The source stays the origin, because it told who it is."""
    if (
        "artist" not in curation.fields
        or why_it_stays(record, "artist", choices, curation.status) is not None
    ):
        return curation
    name, origin = curation.fields["artist"]
    spelling = read_known_artists(connection, record.id).spelling_of(str(name))
    if spelling is None:
        return curation
    return replace(curation, fields={**curation.fields, "artist": (spelling, origin)})


def _best_of(same: Sequence[KnownArtist]) -> KnownArtist:
    return min(
        same,
        key=lambda one: (
            _is_shouted(one.name),
            one.only_in_file_names,
            not one.by_user,
        ),
    )


def _together(same: Sequence[KnownArtist]) -> KnownArtist:
    """Return the spellings of one artist as one, by the best of them."""
    return KnownArtist(
        _best_of(same).name,
        sum(one.works for one in same),
        any(one.by_user for one in same),
        all(one.only_in_file_names for one in same),
    )


def _is_shouted(name: str) -> bool:
    """Tell whether a name is in capitals: a long word of it, or the last name, which
    can be as short as BOL but is no number, as in Hiroshige II."""
    last = name.partition(",")[0].split()[-1:]
    if any(len(word) > 1 and word.isupper() for word in last):
        return last[0].lower() not in NUMBERS
    return any(len(word) >= _SHOUTED and word.isupper() for word in name.split())
