"""What the Curator may know of a work: nothing that only the names of files outside the
art folders tell."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from artwall.art_root.file_names import NamedWork, read_file_names, title_fallback
from artwall.artworks.file_titles import told_by_file, with_title_of_file
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.files.folders import parent_of

MarkIn = Callable[[str], ArtworkKind | None]
"""Returns what a folder is marked as, or the nearest one around it."""


def known_to_curator(record: ArtworkRecord, mark_in: MarkIn) -> ArtworkRecord:
    """Return a work of art with only what the Curator may know of it.

    When no present file is in an art folder, it gets the place where the work hangs if
    the user chose the kind of the work itself, and otherwise none."""
    present = [place for place in record.places if not place.missing]
    places = [place for place in present if place.mark == "art"]
    if not places and "kind" in record.origins.fields:
        places = present[:1]
    paths = [place.relative_path for place in places]
    told = read_file_names(paths)

    def may_know(field: OriginField) -> bool:
        path = record.names_read.get(field)
        return (
            path is None
            # Somebody filled it in since. The title of the file is there below another.
            or not told_by_file(record, field)
            or path in paths
            or mark_in(parent_of(path)) == "art"
        )

    known = replace(
        record, places=tuple(places), relative_path=paths[0] if paths else ""
    )
    # What takes the place of a hidden detail was read from the name of a file as well.
    instead = told.read_from if told else {}
    known = replace(
        known,
        names_read={
            **{one: path for one, path in instead.items() if not may_know(one)},
            **{one: path for one, path in record.names_read.items() if may_know(one)},
        },
    )
    if not may_know("title"):
        known = _with_title(known, told)
    if not may_know("artist"):
        known = replace(known, artist=told.artist if told else None)
    if not may_know("year"):
        known = replace(known, year=told.year if told else None)
    return known


def files_told_by(known: ArtworkRecord) -> set[str]:
    """Return the files whose names or folders are in what the Curator knows of a work:
    those that it has, and those that told its details."""
    told = {
        path for field, path in known.names_read.items() if told_by_file(known, field)
    }
    return told | {place.relative_path for place in known.places}


def _with_title(record: ArtworkRecord, told: NamedWork | None) -> ArtworkRecord:
    """Return a work with the title that the names of its known files tell, in place of
    that of its file."""
    if told is not None:
        read = {**record.names_read, "title": told.read_from["title"]}
        known = with_title_of_file(record, told.title, is_name=False)
        return replace(known, names_read=read)
    first = title_fallback(record.relative_path) if record.places else ""
    return with_title_of_file(record, first, is_name=True)
