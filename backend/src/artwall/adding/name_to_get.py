"""The name that a picture would get: by what the form has now, and by the names that are
taken in its folder."""

from __future__ import annotations

import os
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from artwall.adding.names import FileName, TakenNames, name_of_work
from artwall.adding.waiting import StoredPicture
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import showing_in
from artwall.catalog.saving.edit import (
    FIRST_YEAR,
    LAST_YEAR,
    ArtworkEdit,
    with_changes,
)
from artwall.catalog.saving.texts import next_title


@dataclass(frozen=True)
class NameToGet:
    """What a picture would be called in a folder, as far as is known now."""

    name: str
    numbered: bool


@dataclass(frozen=True)
class TypedName:
    """What the form has now of what names the file. None is as the form started."""

    title: str | None = None
    artist: str | None = None
    year: str | None = None

    def name_of(self, stored: StoredPicture, start: ArtworkRecord) -> FileName:
        """Return the name for a picture of which the form started with these details.
        A year that is not right is left out, and where the title was emptied, the one
        that shows then counts."""
        year = start.year
        if self.year is not None:
            typed = self.year.strip()
            known = typed.isascii() and typed.isdigit() and len(typed) <= 4
            year = int(typed) if known else 0
        title = start.title if self.title is None else self.title
        if not title.strip():
            following = next_title(start)
            title = "" if following is None else following.text.text
        return name_of_work(
            start.artist if self.artist is None else self.artist,
            title,
            year if year and FIRST_YEAR <= year <= LAST_YEAR else None,
            stored.name,
            stored.facts.format,
        )


def name_after(
    edit: ArtworkEdit, start: ArtworkRecord, stored: StoredPicture, chosen: str
) -> FileName:
    """Return the name for a picture that is saved with an edit of these details. A text
    that was looked up counts as it shows in the language of the form, or else in the
    chosen one."""
    work = with_changes(showing_in(start, edit.language or chosen), edit)
    return name_of_work(
        work.artist, work.title, work.year, stored.name, stored.facts.format
    )


def taken_names(place: Path, known: Collection[str]) -> TakenNames:
    """Return the names that are taken in a folder, by what is on the disk and by what the
    catalog knows there."""
    files, folders = set(known), set()
    with os.scandir(place) as entries:
        for entry in entries:
            (folders if entry.is_dir(follow_symlinks=False) else files).add(entry.name)
    return TakenNames.of(files, folders)
