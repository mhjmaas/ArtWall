"""What a cataloged artwork is, and the ID that tells it apart."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from artwall.artworks.origins import Origins

# Both in the order that the filter drawer lists them.
ArtworkKind = Literal["art", "ai-image", "other"]
CurationStatus = Literal[
    "curated", "unable-to-match", "checked-by-you", "waiting", "not-curated"
]


@dataclass(frozen=True)
class Candidate:
    """A result that the Curator considered, without finding it the same work."""

    # The source as it was then, by its ID and name.
    source_id: str
    source: str
    title: str | None
    artist: str | None
    year: int | None
    style: str | None
    description: str | None
    tags: tuple[str, ...]
    picture: str | None
    link: str | None
    # Why the Curator found it no clear match, in its words.
    why: str
    # What to ask its source by for the details that are missing here, if any are.
    details_id: str | None = None


@dataclass(frozen=True)
class ArtworkRecord:
    """Cataloged artwork; collections are sidecar names, not folder membership.

    The wall loads records without the fields that follow Favorite, so there they
    have their defaults.
    """

    id: str
    sha256: str
    relative_path: str
    title: str
    artist: str | None
    year: int | None
    width: int | None
    height: int | None
    orientation: int | None
    format: str | None
    file_size: int
    modified_at: float
    tags: tuple[str, ...] = ()
    collections: tuple[str, ...] = ()
    favorite: bool = False
    description: str | None = None
    style: str | None = None
    # What it is: what its folder gives it, unless a user chose its own kind.
    kind: ArtworkKind = "other"
    folder_kind: ArtworkKind = "other"
    curation_status: CurationStatus = "not-curated"
    curators_notes: str | None = None
    # What the Curator's latest task on it did, in plain words.
    curator_steps: tuple[str, ...] = ()
    # The results that the Curator considered, when it found no clear match.
    curator_candidates: tuple[Candidate, ...] = ()
    origins: Origins = field(default_factory=Origins)
    # What a user took off, so that nothing but a user adds it again.
    removed_tags: tuple[str, ...] = ()
    removed_collections: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON-serializable fields that the wall and detail share."""
        return {
            "id": self.id,
            "sha256": self.sha256,
            "relative_path": self.relative_path,
            "title": self.title,
            "artist": self.artist,
            "year": self.year,
            "tags": list(self.tags),
            "collections": list(self.collections),
            "favorite": self.favorite,
            "width": self.width,
            "height": self.height,
            "orientation": self.orientation,
            "format": self.format,
            "file_size": self.file_size,
            "modified_at": self.modified_at,
        }


def make_artwork_id(sha256: str, relative_path: str) -> str:
    """Build an ID without losing either content identity or catalog location."""
    return f"sha256:{sha256}:{relative_path}"


def path_in_id(artwork_id: str) -> str:
    """Return the path of the file that an Artwork ID was made for."""
    return artwork_id.split(":", 2)[2]
