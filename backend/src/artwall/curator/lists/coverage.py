"""How much of the art a task has looked into."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from artwall.catalog.wall.sections import FolderSection

# How much of the art the folders that were looked into must hold: most of it.
MOST = 0.5


@dataclass(frozen=True)
class Coverage:
    """The folders that were looked into, and how much of the art they hold."""

    folders_seen: int
    folders: int
    works_seen: int
    # The art in the folders that were looked into, of all art, from 0 to 1.
    share: float
    # The largest folders that were not looked into, with their works.
    largest_unseen: tuple[FolderSection, ...]

    @property
    def most(self) -> bool:
        """Tell whether the folders that were looked into hold most of the art."""
        return self.share > MOST

    @property
    def percent(self) -> int:
        """The share as a whole percent, rounded down so that 'most' stays true."""
        return int(self.share * 100)


def coverage_of(
    art_folders: Sequence[FolderSection], seen: Mapping[str, Sequence[str]]
) -> Coverage:
    """Return how much of the art the folders of the works that were seen hold.

    Seen has the folders of every work that was seen, by its ID.
    """
    folders = {folder for those in seen.values() for folder in those}
    total = sum(folder["count"] for folder in art_folders)
    looked = [folder for folder in art_folders if folder["folder"] in folders]
    unseen = sorted(
        (folder for folder in art_folders if folder["folder"] not in folders),
        key=lambda folder: -folder["count"],
    )
    return Coverage(
        folders_seen=len(looked),
        folders=len(art_folders),
        works_seen=len(seen),
        share=sum(folder["count"] for folder in looked) / total if total else 0.0,
        largest_unseen=tuple(unseen[:5]),
    )
