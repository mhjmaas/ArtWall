"""Where a work of art is, as the Curator may know it.

The records that it gets have only the files that it may know (catalog.curators_art).
"""

from __future__ import annotations

from artwall.artworks.record import ArtworkRecord


def art_folders_of(record: ArtworkRecord) -> tuple[str, ...]:
    """Return the folders of a work, "" for the art root."""
    folders = (place.relative_path.rpartition("/")[0] for place in record.places)
    return tuple(dict.fromkeys(folders))


def file_names_of(record: ArtworkRecord) -> list[str]:
    """Return the names of the files, without their endings."""
    names = (place.relative_path.rpartition("/")[2] for place in record.places)
    return [name.rpartition(".")[0] for name in names]


def places_of(record: ArtworkRecord) -> dict[str, object]:
    """Return the file name and the folder of a work, if the Curator may know one, and
    those of its copies when there are any."""
    paths = (place.relative_path.rpartition("/") for place in record.places)
    places = [{"file": name, "folder": folder} for folder, _, name in paths]
    if not places:
        return {}
    first, *copies = places
    return {**first, "copies": copies} if copies else {**first}


def named(record: ArtworkRecord) -> str:
    """Return the title for a step in plain words, if there is one."""
    return f"“{record.title}”" if record.title else "a work without a title"
