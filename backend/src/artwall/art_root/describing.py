"""What new artwork is, by all that its files tell: their sidecars, the picture itself,
and their names."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import TypeVar

from artwall.art_root.file_names import read_file_names, title_fallback
from artwall.art_root.metadata import read_sidecar_metadata
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord

T = TypeVar("T")


def _source_path(root: Path, relative_path: str) -> Path:
    """Resolve a cataloged relative path without escaping the art root."""
    candidate = root.joinpath(*PurePosixPath(relative_path).parts).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise ValueError("Artwork path escapes the art root") from error
    return candidate


def _first(values: Iterable[T | None]) -> T | None:
    return next((value for value in values if value is not None), None)


def described(
    copies: Sequence[ArtworkRecord], root: Path, reads_names: bool
) -> ArtworkRecord:
    """Return new artwork with what its files tell, which are in the order of the wall.

    The first sidecar that has a detail wins, then the picture. The year in a file name
    goes before the date in the picture, which is often when it was scanned or edited.
    That is done here, because the catalog can no longer tell that date from the year
    in a sidecar.
    """
    record = copies[0]
    paths = [copy.relative_path for copy in copies]
    sidecars = [
        read_sidecar_metadata(_source_path(root, path).with_suffix(".json"))
        for path in paths
    ]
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
    )
