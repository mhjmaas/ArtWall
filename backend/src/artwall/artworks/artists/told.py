"""What a source tells about the artist of a work, beside the name that goes to the
work."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from artwall.artworks.origins import Origin


@dataclass(frozen=True)
class ToldArtist:
    """The names that one source has for an artist, and who that is."""

    names: Mapping[str, str]
    """By language, with the one that the source gives the work among them."""
    origin: Origin
    wikidata_id: str | None = None
    """The item of the artist in Wikidata, when the source tells it."""
    is_certain: bool = True
    """The pictures confirmed that the source tells about this very work, or a user said
    so. Otherwise it does not tell who the artist of the work is."""
    found_by: str = ""
    """The name by which the source was asked for this artist, when it has only one of
    that name. It can be another one than those above. The name that shows gives way to
    these when only a file told it, as it does to those of the source that gave the work
    its artist."""
