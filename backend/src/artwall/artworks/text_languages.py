"""Which language a name is in, by who gave it."""

from __future__ import annotations

from urllib.parse import urlsplit

from artwall.artworks.origins import Origin
from artwall.languages.offered import ENGLISH, NOT_KNOWN

# Wikidata, which Artwall asks for English, WikiArt, and the American museums that come
# with Artwall. A user can give those museums another name, and then the link tells.
_ENGLISH_SOURCES = frozenset(
    [
        "Wikidata",
        "WikiArt",
        "Art Institute of Chicago",
        "The Met",
        "Cleveland Museum of Art",
    ]
)
_ENGLISH_SITES = frozenset(
    ["wikidata.org", "wikiart.org", "artic.edu", "metmuseum.org", "clevelandart.org"]
)


def language_told(origin: Origin, chosen: str) -> str:
    """Return the language of a name from this origin: the chosen one for what a user
    typed, English for a source that speaks nothing else, and otherwise that it is not
    known."""
    if origin.type == "user":
        return chosen
    is_english = origin.type == "source" and (
        origin.name in _ENGLISH_SOURCES or _site_of(origin.link) in _ENGLISH_SITES
    )
    return ENGLISH if is_english else NOT_KNOWN


def _site_of(link: str | None) -> str:
    """Return the last two parts of the host of a link, such as "wikidata.org"."""
    try:
        host = urlsplit(link or "").hostname or ""
    except ValueError:
        return ""
    return ".".join(host.split(".")[-2:])
