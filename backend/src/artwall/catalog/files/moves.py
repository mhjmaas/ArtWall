"""Telling which files moved, and which are missing, when some of an artwork are gone.

A file that is gone was moved when the same scan finds a new identical one. With more
of them gone than new, some are missing, and which ones only matters for the kind of the
artwork: a picture must not become art because the drive with its AI image is away.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Collection, Iterable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from typing import NamedTuple

from artwall.artworks.record import ArtworkKind
from artwall.catalog.files.folders import parent_of
from artwall.catalog.files.table import StoredFile

# Of the marks of the folders of one artwork, the strongest gives it its kind.
_STRENGTH: Mapping[ArtworkKind | None, int] = {
    None: 0,
    "art": 1,
    "other": 2,
    "ai-image": 3,
}


class Move(NamedTuple):
    """The path that a file had, and the one that it has now."""

    old: str
    new: str


def still_counts(old: ArtworkKind | None, new: ArtworkKind | None) -> bool:
    """Tell whether the mark of the place that a file left keeps counting beside that
    of its new place: AI images or Other, when that wins. What was art is what its new
    folder says."""
    return old != "art" and _STRENGTH[old] > _STRENGTH[new]


def strongest(marks: Iterable[ArtworkKind | None]) -> ArtworkKind | None:
    """Return the mark that wins, or None when no folder is marked."""
    return max(marks, key=_STRENGTH.__getitem__, default=None)


def find_moves(
    gone: Mapping[str, Sequence[StoredFile]],
    new: Mapping[str, Sequence[str]],
    *,
    stay: Iterable[StoredFile],
    taken: AbstractSet[str],
) -> dict[str, list[Move]]:
    """Pair the files that are gone with new identical ones, by Artwork ID.

    Stay has the files that stayed, and taken the paths that have a file now. A file at
    a taken path was more likely edited there than that it moved and left its name to
    another picture. So it only moved when its whole folder did, or when nothing else
    tells where the new files of its artwork are from."""
    stay = list(stay)
    has_others = {file.artwork_id for file in stay}
    in_use = {parent_of(file.relative_path) for file in stay}

    renamed: defaultdict[str, set[str]] = defaultdict(set)
    for artwork_id, files in gone.items():
        paths = new.get(artwork_id, ())
        if len(files) == len(paths) == 1 and (
            artwork_id not in has_others or files[0].relative_path not in taken
        ):
            renamed[parent_of(files[0].relative_path)].add(parent_of(paths[0]))
    folders = {old: new.pop() for old, new in renamed.items() if len(new) == 1}
    moves: dict[str, list[Move]] = {}
    for artwork_id, files in gone.items():
        paths = new.get(artwork_id, ())
        if not paths:
            continue
        found = _pair_by_folder(
            [
                file
                for file in files
                if file.relative_path not in taken
                or parent_of(file.relative_path) not in in_use
            ],
            paths,
            folders,
        )
        moved, filled = {move.old for move in found}, {move.new for move in found}
        found += pair_files(
            [
                file
                for file in files
                if file.relative_path not in taken and file.relative_path not in moved
            ],
            [path for path in paths if path not in filled],
        )
        if not found and artwork_id not in has_others:
            found = pair_files(files, paths)
        if found:
            moves[artwork_id] = found
    return moves


def _pair_by_folder(
    gone: Iterable[StoredFile], new: Iterable[str], folders: Mapping[str, str]
) -> list[Move]:
    """Pair files of one artwork in folders of which other artworks tell where they
    are now."""
    left = set(new)
    moves = []
    for file in gone:
        old = file.relative_path
        target = folders.get(parent_of(old))
        path = None if target is None else f"{target}/{old.rpartition('/')[2]}"
        if path in left:
            left.remove(path)
            moves.append(Move(old, path))
    return moves


def pair_files(gone: Iterable[StoredFile], new: Collection[str]) -> list[Move]:
    """Pair files of one artwork that are gone with new ones. With fewer new ones, the
    rest is missing, so that starts with the marks that say the least."""
    movers = sorted(gone, key=lambda file: _STRENGTH[file.mark])[: len(new)]
    return _pair_paths([file.relative_path for file in movers], new)


def _pair_paths(old: Iterable[str], new: Collection[str]) -> list[Move]:
    """Pair paths, starting with those that end in the same folders and name."""
    old, left = list(old), list(new)
    pairs: list[Move] = []
    depth = max((path.count("/") + 1 for path in left), default=0)
    for length in range(depth, 0, -1):
        if not old:
            break
        ends: defaultdict[tuple[str, ...], deque[str]] = defaultdict(deque)
        for path in left:
            if path.count("/") + 1 >= length:
                ends[tuple(path.split("/")[-length:])].append(path)
        still: list[str] = []
        for path in old:
            same = ends.get(tuple(path.split("/")[-length:]))
            if same:
                pairs.append(Move(path, same.popleft()))
            else:
                still.append(path)
        taken = {pair.new for pair in pairs}
        old, left = still, [path for path in left if path not in taken]
    return [*pairs, *map(Move._make, zip(old, left, strict=False))]
