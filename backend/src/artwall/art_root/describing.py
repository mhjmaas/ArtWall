"""What new artwork is, by all that its files tell: their sidecars, the picture itself,
and their names."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace
from typing import TypeVar

from artwall.art_root.file_names import read_file_names, title_fallback
from artwall.art_root.sidecars import SidecarReader
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.sidecar import Sidecar
from artwall.languages.offered import NOT_KNOWN

T = TypeVar("T")


def _first(values: Iterable[T | None]) -> T | None:
    return next((value for value in values if value is not None), None)


def with_details(
    records: Sequence[ArtworkRecord],
    previous_ids: Sequence[str | None],
    reader: SidecarReader,
    reads_names: bool,
) -> list[ArtworkRecord]:
    """Return the records of all files of a scan with what the files tell. Those of new
    artwork, which goes on with no other one, get all details. The others only get the
    sidecars that tell their language, for what the catalog has from them."""
    copies: dict[str, list[ArtworkRecord]] = {}
    for record in records:
        copies.setdefault(record.id, []).append(record)
    new = {
        record.id
        for record, previous_id in zip(records, previous_ids, strict=True)
        if previous_id is None
    }
    new_art = {one: _described(copies[one], reader, reads_names) for one in new}
    sidecars = {
        one: _with_language(reader.of_known(copy.relative_path for copy in those))
        for one, those in copies.items()
        if one not in new
    }
    found = []
    for record in records:
        if record.id in new:
            record = replace(
                new_art[record.id],
                relative_path=record.relative_path,
                file_size=record.file_size,
                modified_at=record.modified_at,
            )
        elif sidecars[record.id]:
            record = replace(record, sidecars=sidecars[record.id])
        found.append(record)
    return found


def _described(
    copies: Sequence[ArtworkRecord], reader: SidecarReader, reads_names: bool
) -> ArtworkRecord:
    """Return new artwork with what its files tell, which are in the order of the wall.

    The first sidecar that has a detail wins, then the picture. The year in a file name
    goes before the date in the picture, which is often when it was scanned or edited.
    That is done here, because the catalog can no longer tell that date from the year
    in a sidecar.
    """
    record = copies[0]
    paths = [copy.relative_path for copy in copies]
    sidecars = reader.of_new(paths)
    named = read_file_names(paths) if reads_names else None
    title = _first(sidecar.title for sidecar in sidecars) or record.title
    year = _first(sidecar.year for sidecar in sidecars)
    names_read: dict[OriginField, str] = {}
    title_path = next((path for path in paths if title_fallback(path) == title), None)
    if title_path is not None:
        names_read["title"] = title_path
    if year is None and named is not None and named.year is not None:
        year, names_read["year"] = named.year, named.read_from["year"]
    return replace(
        record,
        title=title,
        title_from_name=title_path is not None,
        names_read=names_read,
        artist=_first((*(sidecar.artist for sidecar in sidecars), record.artist)),
        year=record.year if year is None else year,
        tags=_first(sidecar.tags or None for sidecar in sidecars) or record.tags,
        collections=_first(sidecar.collections or None for sidecar in sidecars) or (),
        description=_first(sidecar.description for sidecar in sidecars),
        sidecars=_with_language(sidecars),
    )


def _with_language(sidecars: Iterable[Sidecar]) -> tuple[Sidecar, ...]:
    return tuple(one for one in sidecars if one.language != NOT_KNOWN)
