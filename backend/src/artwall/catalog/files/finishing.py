"""What a new work is like once the user filled in the form for it."""

from __future__ import annotations

from dataclasses import replace

from artwall.art_root.file_names import title_fallback
from artwall.artworks.record import ArtworkRecord


def finished(work: ArtworkRecord) -> ArtworkRecord:
    """Return a work as it is saved after the user filled in the form."""
    work = _called_after_file(work)
    if not _is_all_filled_in(work):
        return work
    return replace(work, curation_status="checked-by-you", match_not_confirmed=False)


def _called_after_file(work: ArtworkRecord) -> ArtworkRecord:
    """Give a work without a title the name of its file, as a scan does, and forget that
    a name told what the user changed since."""
    names_read = {
        field: path
        for field, path in work.names_read.items()
        if field not in work.origins.fields
    }
    if work.title:
        return replace(work, names_read=names_read)
    if "title" not in work.origins.fields:
        names_read["title"] = work.relative_path
    return replace(
        work,
        title=title_fallback(work.relative_path),
        title_from_name=True,
        names_read=names_read,
    )


def _is_all_filled_in(work: ArtworkRecord) -> bool:
    """Tell whether the Curator would have nothing to find, wherever it came from."""
    return bool(work.artist and work.year and work.style and work.description)
