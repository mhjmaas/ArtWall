"""The languages in which a source can be searched for a title."""

from __future__ import annotations

from artwall.artworks.origins import Origin
from artwall.artworks.text_languages import language_told
from artwall.languages.offered import ENGLISH, NOT_KNOWN
from artwall.lookup.sources.source import (
    RIJKSMUSEUM_ID,
    WIKIDATA_ID,
    WIKIPEDIA_ID,
    Source,
)

_BUILT_IN: dict[str, tuple[str, ...] | None] = {
    # It looks at the labels in every language.
    WIKIDATA_ID: None,
    RIJKSMUSEUM_ID: (ENGLISH, "nl"),
    # A lookup by hand only searches the English one.
    WIKIPEDIA_ID: (ENGLISH,),
}


def languages_of(source: Source) -> tuple[str, ...] | None:
    """Return the languages in which a source has titles, or None for one that has them
    in any, or of which nobody knows it."""
    if source.id in _BUILT_IN:
        return _BUILT_IN[source.id]
    # A user can give a museum that Artwall knows another name, but not another address.
    told = language_told(
        Origin("source", source.name, source.search_address), NOT_KNOWN
    )
    return None if told == NOT_KNOWN else (told,)
