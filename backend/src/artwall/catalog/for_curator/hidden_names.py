"""What the Curator's own words may tell its model once more: nothing about what a user
hid since.

Its notes and its short reasons are about the user's art. From before a folder was
marked as AI images or other pictures, they can still name that folder, a picture in it,
or an artist who is only in such pictures. This is the one place that looks for that.
Such a text is not told, whatever a task is about. It stays with the work, where the
user reads it.

A title or the name of a file in one or two words only counts between quotation marks or
with its ending, because a note about a sunset does not tell of a photo "Sunset".

A description is not looked at: it is made from what a source tells, which knows nothing
of the user's folders, and somebody who is well known can be named in it and in the name
of an AI image as well."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from artwall.art_root.file_names import read_file_names
from artwall.artworks.artists.names import is_nobody
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_reasons import reasons_of, without_reasons
from artwall.artworks.work_texts import texts_of, with_texts
from artwall.catalog.files.folders import parent_of
from artwall.catalog.folder_marks import read_marks
from artwall.catalog.for_curator.hidden_words import (
    ENOUGH_ALONE,
    ByLastName,
    Names,
    Words,
    artist_in_text,
    count_that_say_something,
    is_called_after,
    quoted_in,
    words_in,
)
from artwall.catalog.saving.artists import read_known_artists


@dataclass(frozen=True)
class HiddenNames:
    """The names that are hidden from the Curator, for all of its notes."""

    anywhere: Names
    """Those that count wherever they stand."""
    quoted: frozenset[Words]
    """Those that only count between quotation marks."""

    def are_in(self, text: str) -> bool:
        """Tell whether a text about no work in particular has any of them."""
        return HiddenForWork(self, Names(()), frozenset()).are_in(text)

    def of_work(self, record: ArtworkRecord, known: ArtworkRecord) -> HiddenForWork:
        """Return them for the notes on one work."""
        return HiddenForWork(
            self, Names(_told_by_hidden_files(record, known)), _known_of(known)
        )


@dataclass(frozen=True)
class HiddenForWork:
    """The same for the notes on one work, beside which stand the names of its own
    hidden files, and what the Curator knows of it anyway. The list that all works share
    is large, so it is never made anew."""

    shared: HiddenNames
    own: Names
    known: frozenset[Words]

    def are_in(self, text: str) -> bool:
        """Tell whether a text has any of them, in any letter case and without
        accents."""
        words = words_in(text)
        found = (*self.own.found_in(words), *self.shared.anywhere.found_in(words))
        if any(name not in self.known for name in found):
            return True
        return bool((quoted_in(text) & self.shared.quoted) - self.known)


def _told_by_hidden_files(
    record: ArtworkRecord, known: ArtworkRecord
) -> Iterable[Words]:
    """Return what the names of the hidden files of a work tell about it: those files,
    and the title and the artist in their names."""
    paths = {place.relative_path for place in record.places}
    paths |= set(record.names_read.values())
    paths -= {place.relative_path for place in known.places}
    for path in paths - set(known.names_read.values()):
        names = [path.rpartition("/")[2].rpartition(".")[0]]
        if told := read_file_names([path]):
            names += filter(None, [told.title, told.artist])
        yield from filter(count_that_say_something, map(words_in, names))


def _known_of(known: ArtworkRecord) -> frozenset[Words]:
    """Return what the Curator knows of a work anyway: what it is called, its artist,
    its files, and their folders."""
    paths = [place.relative_path for place in known.places]
    folders = [parent_of(path) for path in paths]
    files = [path.rpartition("/")[2] for path in paths]
    titles = [one.text for one in texts_of(known, "title").values()]
    names = [
        *titles,
        *folders,
        *(part for folder in folders for part in folder.split("/")),
        *files,
        *(file.rpartition(".")[0] for file in files),
    ]
    return frozenset(map(words_in, names))


def read_hidden_names(connection: sqlite3.Connection) -> HiddenNames:
    """Return the names of the folders and works that are hidden from the Curator, and
    of the artists who are only in those."""
    artists = _Artists.read(connection)
    folders, files = _folders_and_files(connection)
    anywhere = {*artists.hidden, *_folders_that_count(folders, artists)}
    quoted: set[Words] = set()
    titles = _titles(connection)
    names = {words_in(name.rpartition(".")[0]) for name in files[False]}
    known = {words_in(name.rpartition(".")[0]) for name in files[True]}
    for name in (titles[False] - titles[True]) | (names - known - titles[True]):
        said = count_that_say_something(name)
        if said >= ENOUGH_ALONE:
            anywhere.add(name)
        elif said:
            quoted.add(name)
    # With its ending, a name is that of a file and of nothing else.
    anywhere |= set(map(words_in, files[False])) - set(map(words_in, files[True]))
    return HiddenNames(Names(anywhere), frozenset(quoted))


def _folders_and_files(
    connection: sqlite3.Connection,
) -> tuple[dict[bool, set[str]], dict[bool, set[str]]]:
    """Return the paths of the folders and the names of the files, each those that are
    hidden, and those that the Curator may know."""
    folders: dict[bool, set[str]] = {False: set(), True: set()}
    files: dict[bool, set[str]] = {False: set(), True: set()}
    for path, is_known in connection.execute(
        "SELECT artwork_files.relative_path, mark IS 'art' AND kind = 'art'"
        " FROM artwork_files JOIN (SELECT id, kind FROM artworks"
        " UNION ALL SELECT id, kind FROM missing_artworks) ON id = artwork_id"
    ):
        folders[bool(is_known)].add(parent_of(path))
        files[bool(is_known)].add(path.rpartition("/")[2])
    for folder, kind in read_marks(connection).items():
        if kind != "art":
            folders[False].add(folder)
    folders[False] -= folders[True]
    return folders, files


def _folders_that_count(
    folders: dict[bool, set[str]], artists: _Artists
) -> Iterable[Words]:
    """Return the names of hidden folders, each with those around it and alone. One that
    is called after an artist of the art tells nothing alone."""
    known = {words_in(part) for folder in folders[True] for part in folder.split("/")}
    for folder in folders[False]:
        parts = folder.split("/")
        for name in (words_in(folder), *map(words_in, parts)):
            is_whole = len(parts) > 1 and name == words_in(folder)
            if name in known or not count_that_say_something(name):
                continue
            if is_whole or not is_called_after(name, artists.known):
                yield name


def _titles(connection: sqlite3.Connection) -> dict[bool, set[Words]]:
    """Return the titles of the works in every language, those of hidden works and those
    of art."""
    found: dict[bool, set[Words]] = {False: set(), True: set()}
    for title, is_known in connection.execute(
        "SELECT text, work IN (SELECT number FROM artworks WHERE kind = 'art'"
        " UNION ALL SELECT number FROM missing_artworks WHERE kind = 'art') AS known"
        " FROM artwork_texts WHERE part IN ('title', 'file-title') AND text != ''"
        " GROUP BY text, known"
    ):
        found[bool(is_known)].add(words_in(title))
    return found


@dataclass(frozen=True)
class _Artists:
    """The artists, by whether the Curator may know them."""

    hidden: frozenset[Words]
    """How a text can name those who are only in hidden works."""
    known: ByLastName
    """The others."""

    @classmethod
    def read(cls, connection: sqlite3.Connection) -> _Artists:
        """Read them with their names in every language."""
        names: defaultdict[int, set[str]] = defaultdict(set)
        for artist_id, name in connection.execute(
            "SELECT entry_id, text FROM entry_texts WHERE part = 'name'"
            " AND entry_id IN (SELECT artist_id FROM artworks"
            " UNION SELECT artist_id FROM missing_artworks)"
        ):
            names[artist_id].add(name)
        known_names = read_known_artists(connection, without="").names
        by_last_name: defaultdict[str, list[frozenset[str]]] = defaultdict(list)
        by_word: defaultdict[str, list[frozenset[str]]] = defaultdict(list)
        for name in known_names:
            words = words_in(name)
            if not words:
                continue
            last = artist_in_text(name).last_name or words[-1]
            by_last_name[last].append(frozenset(words))
            for word in words:
                by_word[word].append(frozenset(words))
        hidden: set[Words] = set()
        for those in names.values():
            if not those.isdisjoint(known_names):
                continue
            for name in those:
                if is_nobody(name):
                    continue
                called = artist_in_text(name)
                words = words_in(name)
                # "Rembrandt" tells nothing beside art by Rembrandt van Rijn.
                if not words or any(
                    other.issuperset(words) for other in by_word.get(words[-1], ())
                ):
                    continue
                hidden |= called.written
                if called.last_name not in by_word:
                    hidden.add((called.last_name,))
        return cls(frozenset(filter(count_that_say_something, hidden)), by_last_name)


def without_hidden_names(
    record: ArtworkRecord,
    known: ArtworkRecord,
    read_hidden: Callable[[], HiddenNames],
) -> ArtworkRecord:
    """Return a work as the Curator may know it, given without what it may not know of
    its details, without the notes and reasons that name anything hidden. What is hidden
    is only read when there is anything to look at."""
    notes = texts_of(known, "notes")
    if not any(one.text for one in notes.values()) and not reasons_of(known):
        return known
    hidden = read_hidden().of_work(record, known)
    if any(hidden.are_in(one.text) for one in notes.values()):
        # Another language says the same, and was made from it.
        known = with_texts(known, "notes", {})
    return without_reasons(known, hidden.are_in)
