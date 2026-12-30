"""The artists of the artworks: finding those with a name like another one, and which
spelling of a name the Curator goes on with."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace

from artwall.artworks.artists.alike import AlikeArtists
from artwall.artworks.artists.names import is_shouted, tell_apart, written_out
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import Curation
from artwall.catalog.saving.what_stays import why_it_stays

# By the whole key of a file. With only its artwork, SQLite chooses to go through all
# files that are there, for each work anew.
_READ_FROM_AN_ART_FOLDER = (
    "EXISTS (SELECT 1 FROM artwork_files WHERE artwork_id = artworks.id"
    " AND relative_path = read_from AND missing = 0 AND mark = 'art')"
)


@dataclass(frozen=True)
class KnownArtist:
    """An artist by the name that shows, with how many works of art they have. Several can
    be the same one with the name spelled in several ways, and together they are one with
    the best of those."""

    name: str
    works: int
    by_user: bool = False
    """A user filled it in."""
    only_in_file_names: bool = False
    """Nothing but the names of files tells it, which are often wrong."""
    other_names: tuple[str, ...] = ()
    """Those in other languages, and from before."""


def read_alike_artists(connection: sqlite3.Connection) -> AlikeArtists:
    """Return the artists of all artworks to search in by every name that they have, the
    most used first."""
    names = dict(
        connection.execute(
            "SELECT artist.id, name FROM artworks"
            " JOIN list_entries AS artist ON artist.id = artist_id"
            " GROUP BY artist_id ORDER BY COUNT(*) DESC, name"
        ).fetchall()
    )
    others: dict[str, list[str]] = {}
    for artist_id, those in _other_names(connection).items():
        if artist_id in names:
            others.setdefault(names[artist_id], []).extend(those)
    return AlikeArtists(dict.fromkeys(names.values()), others)


def _other_names(
    connection: sqlite3.Connection, *, by_the_curator: bool = True
) -> dict[int, tuple[str, ...]]:
    """Return the names that artists have beside the one that shows, by their IDs, also
    those that only the Curator gave unless told otherwise."""
    found: defaultdict[int, list[str]] = defaultdict(list)
    for artist_id, name in connection.execute(
        "SELECT DISTINCT id, text FROM entry_texts JOIN list_entries ON id = entry_id"
        " WHERE list_name = 'artist' AND part = 'name' AND text != name"
        " AND (? OR json_extract(origin, '$.type') != 'curator')",
        (by_the_curator,),
    ):
        found[artist_id].append(name)
    return {artist_id: tuple(names) for artist_id, names in found.items()}


class KnownArtists:
    """The artists of the user's art, by how their names are written."""

    def __init__(self, known: Iterable[KnownArtist]) -> None:
        """Take every one that has a name of its own, the most used first."""
        self._spellings: dict[tuple[str, ...], list[KnownArtist]] = {}
        self._known = list(known)
        for one in self._known:
            # A son is not his father, whom another language calls by the same name.
            others = (
                name for name in one.other_names if not tell_apart([name], [one.name])
            )
            for written in dict.fromkeys(map(written_out, (one.name, *others))):
                if written:
                    self._spellings.setdefault(written, []).append(one)

    @property
    def names(self) -> set[str]:
        """Every name that one of them has, in every spelling."""
        return {name for one in self._known for name in (one.name, *one.other_names)}

    def spelling_of(self, name: str) -> str | None:
        """Return how the art spells a name that it has already, or None when it does
        not have it. That is the same name in other capitals, without accents, or turned
        around.

        A spelling of the user goes first, and then the most used one, but one in
        capitals only when there is no other. Names of files count least, so what a
        source tells goes before those."""
        written = written_out(name)
        same = self._spellings.get(written, [])
        # Who shows the name goes before those who have it in another language.
        same = [one for one in same if written_out(one.name) == written] or same
        if all(one.only_in_file_names for one in same):
            return None
        best = _best_of(same).name
        return name if is_shouted(best) and not is_shouted(name) else best

    def like(self, name: str) -> list[KnownArtist]:
        """Return the artists that can be the one with this name, the most alike first
        and each in one spelling. None when the art has the name itself."""
        if self.spelling_of(name) is not None:
            return []
        own = written_out(name)
        others: dict[str, tuple[str, ...]] = {}
        by_first_spelling = {}
        for one in self._known:
            written = written_out(one.name)
            if written and written != own:
                first = self._spellings[written][0].name
                by_first_spelling[first] = self._spellings[written]
                others[first] = (*others.get(first, ()), *one.other_names)
        return [
            _together(by_first_spelling[alike])
            for alike in AlikeArtists(by_first_spelling, others).like(name)
        ]


def _of_the_art(which: str) -> str:
    """Select the artists that the Curator may know, by the works of art that a condition
    chooses."""
    return (
        "SELECT artist_id, COUNT(*) AS works, MAX(origin IS 'user') AS by_a_user,"
        " MIN(origin IS NULL AND read_from IS NOT NULL) AS only_in_file_names FROM ("
        "SELECT artist_id, json_extract(origins, '$.fields.artist.type') AS origin,"
        " json_extract(names_read, '$.artist') AS read_from,"
        " id FROM artworks"
        f" WHERE kind = 'art' AND artist_id IS NOT NULL AND {which}) AS artworks"
        " WHERE origin IS NOT NULL OR read_from IS NULL"
        f" OR {_READ_FROM_AN_ART_FOLDER}"
        " GROUP BY artist_id"
    )


def known_among(
    connection: sqlite3.Connection, artist_ids: Collection[int]
) -> set[int]:
    """Return those of the artists whom the Curator may know from the art. This looks
    only at their own works, because the page of an artwork waits for it."""
    found = connection.execute(
        _of_the_art("artist_id IN (SELECT value FROM json_each(?))"),
        (json.dumps(list(artist_ids)),),
    )
    return {row["artist_id"] for row in found}


def read_known_artists(connection: sqlite3.Connection, without: str) -> KnownArtists:
    """Return the artists of the art but for one work.

    Of names that were only read from the names of files, the Curator may only know those
    in folders that count as art."""
    others_works = _of_the_art("id != ?")
    found = connection.execute(
        "SELECT artist_id, name, works, by_a_user, only_in_file_names"
        f" FROM ({others_works}) JOIN list_entries ON list_entries.id = artist_id"
        " ORDER BY works DESC, name",
        (without,),
    ).fetchall()
    # A name that only the Curator gave never tells that a match is by the same artist.
    others = _other_names(connection, by_the_curator=False)
    return KnownArtists(
        KnownArtist(
            name,
            works,
            bool(by_user),
            bool(only_in_file_names),
            others.get(artist_id, ()),
        )
        for artist_id, name, works, by_user, only_in_file_names in found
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
            is_shouted(one.name),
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
