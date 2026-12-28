"""Which language a name or a text is in, by who gave it."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from artwall.artworks.origins import Origin
from artwall.languages.offered import ENGLISH, NOT_KNOWN

# Wikidata, whose English texts Artwall shows first, WikiArt, and the American museums
# that come with Artwall. A user can give those museums another name, and then the link
# tells.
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

_CODE = re.compile("[a-z]{2,3}")


def language_told(origin: Origin, chosen: str, curators: str = NOT_KNOWN) -> str:
    """Return the language of a name or a text from this origin: the chosen one for what
    a user typed, that of an article in Wikipedia, English for a source that speaks
    nothing else, and otherwise that it is not known. What the Curator writes is in the
    language that is told for it.

    A result of a source that marks its languages tells them itself, in
    lookup/results/in_languages.py."""
    if origin.type == "user":
        return chosen
    if origin.type == "curator":
        return curators
    if origin.type == "source" and (article := _of_wikipedia(origin.link)):
        return article
    is_english = origin.type == "source" and (
        origin.name in _ENGLISH_SOURCES or _site_of(origin.link) in _ENGLISH_SITES
    )
    return ENGLISH if is_english else NOT_KNOWN


def _of_wikipedia(link: str | None) -> str | None:
    """Return the language of an article in Wikipedia, which its address starts with, or
    None for another link."""
    host = _host_of(link)
    if not host.endswith(".wikipedia.org"):
        return None
    code = host.partition(".")[0]
    # The only one of them that is called by another word than a code.
    if code == "simple":
        return ENGLISH
    return code if code != "www" and _CODE.fullmatch(code) else None


def _site_of(link: str | None) -> str:
    """Return the last two parts of the host of a link, such as "wikidata.org"."""
    return ".".join(_host_of(link).split(".")[-2:])


def _host_of(link: str | None) -> str:
    try:
        return urlsplit(link or "").hostname or ""
    except ValueError:
        return ""
