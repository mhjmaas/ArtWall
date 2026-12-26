"""What a scan makes of the artworks and files that the catalog knows.

Identical files are one artwork, whose ID is the hash of their content. So a scan only
has to look further for content that is new: a file that changed goes on with the
details of the artwork that it was a file of.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import chain

from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.catalog.codec import ArtworkTable
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.moves import Move, find_moves, pair_files
from artwall.catalog.files.table import StoredFile, read_files


@dataclass(frozen=True)
class Matches:
    """What a scan found of the catalog, before it is published."""

    # The artworks whose stored details each artwork of the scan has, by Artwork ID:
    # its own, or those of the one that its file was before it changed.
    details_of: Mapping[str, str]
    # The artworks that go on with other content, by the ID that they had.
    goes_on: Mapping[str, str]
    # Those that were missing and are there again.
    returned: frozenset[str]
    # Those without any file from now on.
    lost: frozenset[str]
    # The files that are missing after the scan, with the ID that their artwork has.
    missing: list[StoredFile]
    # The files that are at another path now, as they were, with that path.
    moved_files: list[tuple[StoredFile, str]]
    # Where artworks that were missing returned to, by Artwork ID, from the paths that
    # they are missing from.
    returned_elsewhere: Mapping[str, list[Move]]
    # Where files are now that were in art folders, by the paths that they had.
    art_moved: Mapping[str, str]
    # The folders that directly held the files that are not missing.
    folders_before: set[str]

    def previous(self, artwork_id: str) -> str | None:
        """Return the artwork that has the details, or None for a new one."""
        return self.details_of.get(artwork_id)

    def follow_names(self, record: ArtworkRecord) -> ArtworkRecord:
        """Let what an artwork keeps of the names that told its details follow the
        files, but not from outside the art folders into one: that name stays one that
        the Curator may not know."""
        names = {
            field: self.art_moved.get(path, path)
            for field, path in record.names_read.items()
        }
        return replace(record, names_read=names)

    @property
    def moved(self) -> list[Move]:
        """The paths of the files that are at another path now."""
        return [Move(file.relative_path, new) for file, new in self.moved_files]

    @property
    def copied(self) -> list[tuple[str, str]]:
        """The artworks that a changed copy became, each after the one that it was a
        copy of."""
        return [
            (old, new)
            for new, old in self.details_of.items()
            if new != old and self.goes_on.get(old) != new
        ]


class _Scan:
    """The files of a scan, in the order of the wall."""

    def __init__(self, scanned: Iterable[tuple[str, str]]) -> None:
        """Take the path of each file, with the artwork that is there."""
        self.at: dict[str, str] = {}
        # The paths of each artwork.
        self.paths: dict[str, list[str]] = {}
        for path, artwork_id in scanned:
            self.at[path] = artwork_id
            self.paths.setdefault(artwork_id, []).append(path)

    def is_there(self, file: StoredFile) -> bool:
        """Tell whether a file still has the content of its artwork."""
        return self.at.get(file.relative_path) == file.artwork_id

    def new_paths(self, files: Iterable[StoredFile]) -> dict[str, list[str]]:
        """Return where new files are of the artworks that miss any of these files."""
        known: defaultdict[str, set[str]] = defaultdict(set)
        incomplete: set[str] = set()
        for file in files:
            known[file.artwork_id].add(file.relative_path)
            if file.missing or not self.is_there(file):
                incomplete.add(file.artwork_id)
        return {
            one: [path for path in self.paths[one] if path not in known[one]]
            for one in incomplete & self.paths.keys()
        }


def match_files(
    connection: sqlite3.Connection, scanned: Sequence[ArtworkRecord]
) -> Matches:
    """Compare the files of a scan, in the order of the wall, with those of the
    catalog."""
    scan = _Scan((record.relative_path, record.id) for record in scanned)
    return _match(connection, scan, read_files(connection))


def match_returned(connection: sqlite3.Connection, returned: ArtworkRecord) -> Matches:
    """Compare the catalog with what a scan would find once a work without any file that
    can be opened has this one, and everything else is as it was."""
    files = read_files(connection)
    others = [
        (file.relative_path, file.artwork_id)
        for file in files
        if not file.missing and file.artwork_id != returned.id
    ]
    scan = _Scan([*others, (returned.relative_path, returned.id)])
    return _match(connection, scan, files)


def _match(
    connection: sqlite3.Connection, scan: _Scan, files: list[StoredFile]
) -> Matches:
    present = _ids(connection, "artworks")
    were_missing = _ids(connection, "missing_artworks")
    gone: defaultdict[str, list[StoredFile]] = defaultdict(list)
    for file in files:
        if not file.missing and not scan.is_there(file):
            gone[file.artwork_id].append(file)
    new_paths = scan.new_paths(files)
    stay = [file for file in files if not file.missing and scan.is_there(file)]
    moves = find_moves(gone, new_paths, stay=stay, taken=scan.at.keys())

    # The files that have new content now, and the artwork that each was a file of.
    changed: dict[str, str] = {}
    known = present | were_missing
    for artwork_id, those in gone.items():
        moved = {move.old for move in moves.get(artwork_id, ())}
        for file in those:
            now = scan.at.get(file.relative_path)
            if now not in known and now is not None and file.relative_path not in moved:
                changed[file.relative_path] = artwork_id
    details_of = _details_of(scan, known, changed, files)
    goes_on = _goes_on(scan, changed, details_of)
    missing = _still_missing(scan, files, goes_on, moves)
    returned_elsewhere = _elsewhere(missing, new_paths, were_missing)
    in_art = {file.relative_path for file in files if file.mark == "art"}
    lost = present - scan.paths.keys() - goes_on.keys()
    return Matches(
        details_of=details_of,
        goes_on=goes_on,
        returned=frozenset(were_missing & scan.paths.keys()),
        lost=frozenset(lost),
        missing=missing,
        moved_files=[
            (file, new)
            for artwork_id, found in moves.items()
            for file, new in _files_of(found, gone[artwork_id])
        ],
        returned_elsewhere=returned_elsewhere,
        art_moved={
            move.old: move.new
            for move in chain(*moves.values(), *returned_elsewhere.values())
            if move.old in in_art
        },
        folders_before=_folders_that_stay(files, missing),
    )


def _files_of(
    moves: Iterable[Move], files: Iterable[StoredFile]
) -> list[tuple[StoredFile, str]]:
    by_path = {file.relative_path: file for file in files}
    return [(by_path[move.old], move.new) for move in moves]


def _ids(connection: sqlite3.Connection, table: ArtworkTable) -> set[str]:
    return {one for (one,) in connection.execute(f"SELECT id FROM {table}")}


def _details_of(
    scan: _Scan, known: set[str], changed: Mapping[str, str], files: list[StoredFile]
) -> dict[str, str]:
    """Return the artwork that has the details of each artwork of the scan."""
    # An artwork that changed while a copy was missing goes on with other content than
    # that copy, which starts with the same details when it returns.
    earlier = {
        make_artwork_id(file.sha256): file.artwork_id for file in files if file.missing
    }
    details_of = {}
    for artwork_id, paths in scan.paths.items():
        if artwork_id in known:
            details_of[artwork_id] = artwork_id
            continue
        # The first of its files that changed into it.
        old = next((changed[path] for path in paths if path in changed), None)
        old = old or earlier.get(artwork_id)
        if old is not None:
            details_of[artwork_id] = old
    return details_of


def _goes_on(
    scan: _Scan, changed: Mapping[str, str], details_of: Mapping[str, str]
) -> dict[str, str]:
    """Return the artworks of which every file changed, with the one that each goes on
    as: that of its first file."""
    goes_on: dict[str, str] = {}
    for path, new in scan.at.items() if changed else ():
        old = changed.get(path)
        if old and old not in scan.paths and details_of[new] == old:
            goes_on.setdefault(old, new)
    return goes_on


def _still_missing(
    scan: _Scan,
    files: list[StoredFile],
    goes_on: Mapping[str, str],
    moves: Mapping[str, list[Move]],
) -> list[StoredFile]:
    """Return the files that are missing from now on, those of lost artworks too."""
    moved = {(one, move.old) for one, found in moves.items() for move in found}
    missing = []
    for file in files:
        path = file.relative_path
        now = scan.at.get(path)
        there = file.artwork_id in scan.paths
        content = make_artwork_id(file.sha256)
        # A missing copy is one of the artwork with its content. While there is none,
        # because all other copies changed, it goes with the one that they became.
        artwork_id = (
            content
            if file.missing and content in scan.paths
            else goes_on.get(file.artwork_id, file.artwork_id)
        )
        if now == artwork_id:
            continue
        if file.missing:
            # Or it returned as an artwork of its own.
            is_missing = now != content
        elif there or file.artwork_id in goes_on:
            # Or the file is there with other content.
            is_missing = now is None and (file.artwork_id, path) not in moved
        else:
            is_missing = True
        if is_missing:
            missing.append(file._replace(artwork_id=artwork_id, missing=True))
    return missing


def _elsewhere(
    missing: Iterable[StoredFile],
    new_paths: Mapping[str, list[str]],
    were_missing: Collection[str],
) -> dict[str, list[Move]]:
    """Pair the files that artworks which returned still miss with their new files."""
    missing_of: defaultdict[str, list[StoredFile]] = defaultdict(list)
    for file in missing:
        if file.artwork_id in were_missing and new_paths.get(file.artwork_id):
            missing_of[file.artwork_id].append(file)
    return {one: pair_files(those, new_paths[one]) for one, those in missing_of.items()}


def _folders_that_stay(
    files: Iterable[StoredFile], missing: Iterable[StoredFile]
) -> set[str]:
    """Return the folders that directly held a file that is not missing now."""
    gone = {file.relative_path for file in missing}
    return {
        parent_of(file.relative_path)
        for file in files
        if not file.missing and file.relative_path not in gone
    }
