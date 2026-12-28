"""What a cataloged artwork is, and the ID that tells it apart."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from artwall.artworks.origins import OriginField, Origins
from artwall.artworks.reasons import Reason
from artwall.artworks.sidecar import Sidecar
from artwall.artworks.texts import Texts
from artwall.core.codes import ToldCode
from artwall.languages.offered import ENGLISH, NOT_KNOWN

WorkPart = Literal["title", "description", "notes"]
"""What of a work can have a text in each language. The notes are the Curator's."""
StoredPart = WorkPart | Literal["file-title", "file-name"]
"""What is kept with those, and never shows: file_titles.py tells what for."""

# Both in the order that the filter drawer lists them.
ArtworkKind = Literal["art", "ai-image", "other"]
CurationStatus = Literal[
    "curated", "unable-to-match", "checked-by-you", "waiting", "not-curated"
]
# What the filter for the status can ask for: a status, or the works among the curated
# and waiting ones whose match no picture confirmed.
StatusFilter = Literal[
    "curated",
    "match-not-confirmed",
    "unable-to-match",
    "checked-by-you",
    "waiting",
    "not-curated",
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
    why: Reason
    # What to ask its source by for the details that are missing here, if any are.
    details_id: str | None = None
    # Whether its source only shows the picture on its own page. False also for the
    # results that were kept before Artwall asked.
    picture_not_shared: bool = False
    # Its texts and the names of its artist by language, each only where the source
    # tells more than the one above, or a language that nobody can tell from the source
    # alone.
    titles: Mapping[str, str] = field(default_factory=dict)
    descriptions: Mapping[str, str] = field(default_factory=dict)
    artist_names: Mapping[str, str] = field(default_factory=dict)
    # The item of its artist in Wikidata, when the source tells it.
    artist_id: str | None = None


@dataclass(frozen=True)
class Place:
    """A file with the picture of an artwork, or where one is missing from."""

    relative_path: str
    file_size: int
    modified_at: float
    missing: bool = False
    # What its folder is marked as, or the nearest one around it that has a mark.
    mark: ArtworkKind | None = None


@dataclass(frozen=True)
class ArtworkRecord:
    """Cataloged artwork; collections are sidecar names, not folder membership.

    Identical files are one artwork. Its path, size, and time are those of the file
    in the place where it hangs. The wall loads records without the fields that follow
    Favorite, so there they have their defaults.

    Its title, description, and notes are what shows of its texts. Change those with
    work_texts.with_texts, which keeps all of it together.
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
    # The language of the title that shows.
    title_language: str = NOT_KNOWN
    description: str | None = None
    style: str | None = None
    # What it is: what its folder gives it, unless a user chose its own kind.
    kind: ArtworkKind = "other"
    folder_kind: ArtworkKind = "other"
    curation_status: CurationStatus = "not-curated"
    # Its details come from a match that no picture confirmed. False also says that
    # there is no match, that the user checked it, or that nothing is known about it.
    match_not_confirmed: bool = False
    # All texts of the title, the description, and the notes. A work that was just
    # scanned has none of them here: work_texts.texts_of tells what they are then.
    texts: Mapping[StoredPart, Texts] = field(default_factory=dict)
    # The language that those show in.
    shown_in: str = ENGLISH
    # What the Curator wrote, and nothing of Artwall's.
    curators_notes: str | None = None
    # What Artwall tells below them: about the Curator's latest run, and why the Curator
    # gave up on the work since. A reason of the Curator among them has its languages.
    artwalls_notes: tuple[ToldCode, ...] = ()
    # What the Curator's latest task on it did: codes, or the words of an earlier Artwall
    # that no code stands for.
    curator_steps: tuple[ToldCode | str, ...] = ()
    # The results that the Curator considered, when it found no clear match.
    curator_candidates: tuple[Candidate, ...] = ()
    origins: Origins = field(default_factory=Origins)
    # What a user took off, so that nothing but a user adds it again.
    removed_tags: tuple[str, ...] = ()
    removed_collections: tuple[str, ...] = ()
    # Its style, tags, and collections without a name in the language that they show in,
    # with the language that they have one in.
    names_in_other_languages: Mapping[str, str] = field(default_factory=dict)
    # What an address has to filter by its artist, style, tags, and collections, where that
    # is more than the name: by the parameter of the address, and by the name.
    filter_values: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    # The title that shows is only the name of a file, for want of a better one.
    title_from_name: bool = False
    # The files whose names told the title, the artist, or the year, wherever they are
    # now. It says nothing about a field with an origin.
    names_read: Mapping[OriginField, str] = field(default_factory=dict)
    # All its files, in the order of the wall, with the missing ones last.
    places: tuple[Place, ...] = ()
    # The names of its artist that somebody else than the Curator gave, in any language,
    # only for the Curator's tasks: the catalog keeps them with the artist.
    artist_names: tuple[str, ...] = ()
    # Those of its files that tell their language, only when it was just scanned.
    sidecars: tuple[Sidecar, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON-serializable fields that the wall and detail share."""
        return {
            "id": self.id,
            "sha256": self.sha256,
            "relative_path": self.relative_path,
            "title": self.title,
            "title_language": self.title_language,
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


def make_artwork_id(sha256: str) -> str:
    """Build the ID of an artwork from the hash of its content, wherever its files
    are."""
    return f"sha256:{sha256}"


def without_path(artwork_id: str) -> str:
    """Return an Artwork ID as it is now. Older ones had the path of a file after the
    hash."""
    return ":".join(artwork_id.split(":", 2)[:2])
