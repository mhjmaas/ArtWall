"""What each source asks of Artwall: how often to ask, and how to say who is asking.

Checked in the documentation of each source on 2026-12-20:

- Wikidata allows 200 requests a minute to a client that names itself with contact
  information, and 10 to one that does not, with at most 3 at the same time.
  Wikimedia limits all its sites together, so pictures from Commons count along.
  It also asks for compressed answers, except for pictures, checked on 2026-12-21.
  https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits
  https://wikitech.wikimedia.org/wiki/Robot_policy
- The Art Institute of Chicago allows 60 a minute without an account. Its firewall
  refused a User-Agent with a link in it, so the contact goes in a header of its own.
  Its pictures are on another server, which refuses requests without that header,
  checked on 2026-12-21.
  https://github.com/art-institute-of-chicago/data-aggregator
- The Met allows 80 requests a second. https://metmuseum.github.io/
- The Cleveland Museum of Art tells no limit, but may set one, checked on 2026-12-22.
  https://openaccess-api.clevelandart.org/
- The Rijksmuseum tells no limit, checked on 2026-12-23. A search takes up to 22 small
  requests, so once a second would keep a user waiting.
  https://data.rijksmuseum.nl/docs/
- WikiArt allows 4 requests a second and 400 an hour with free keys, checked on
  2026-12-21. https://www.wikiart.org/en/App/GetApi
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from artwall import __version__
from artwall.lookup.source import (
    CLEVELAND_ID,
    RIJKSMUSEUM_ID,
    WIKIART_ID,
    WIKIPEDIA_ID,
    Limits,
    Server,
    Source,
)

PROJECT_PAGE = "https://github.com/mhjmaas/ArtWall"
"""The contact information when the user gave no contact address."""
PLAIN_USER_AGENT = "Artwall"
CONTACT_PLACE = "{contact}"

WIKIDATA = "wikidata"
"""The ID of the built-in Wikidata source, whose limit all Wikimedia sites share."""
_WIKIMEDIA_SITES = ("wikidata.org", "wikimedia.org", "wikipedia.org")


@dataclass(frozen=True)
class Etiquette:
    """What one source asks."""

    limits: Limits
    """What it allows, which a user may change."""
    allows: str
    """The same, in words for the user."""
    contact_in_user_agent: bool = False
    contact_header: str | None = None
    """The name of a header for "Artwall (contact)", for a source that asks for it."""
    asks_for_gzip: bool = False
    """Whether it wants its answers to be asked for compressed, to send less."""
    picture_server: Server | None = None
    """Where its pictures are, when that server wants to know who is asking as well."""


UNKNOWN = Etiquette(
    Limits(per_minute=60, at_once=1),
    "Artwall does not know this source’s limit, so it starts carefully.",
)
_KNOWN = {
    WIKIDATA: Etiquette(
        Limits(per_minute=200, at_once=1),
        "Wikidata allows 200 a minute when Artwall says who it is.",
        contact_in_user_agent=True,
        asks_for_gzip=True,
    ),
    WIKIPEDIA_ID: Etiquette(
        Limits(per_minute=200, at_once=1),
        "Wikipedia shares the limit of Wikidata, 200 a minute for both together.",
        contact_in_user_agent=True,
        asks_for_gzip=True,
    ),
    "art-institute-of-chicago": Etiquette(
        Limits(per_minute=60, at_once=1),
        "The Art Institute allows 60 a minute.",
        contact_header="AIC-User-Agent",
        picture_server=("https", "www.artic.edu", None),
    ),
    "the-met": Etiquette(
        Limits(per_minute=4_800, at_once=1), "The Met allows 80 a second."
    ),
    CLEVELAND_ID: Etiquette(
        Limits(per_minute=60, at_once=1),
        "The Cleveland Museum of Art tells no limit, so Artwall asks carefully.",
    ),
    RIJKSMUSEUM_ID: Etiquette(
        Limits(per_minute=240, at_once=1),
        "The Rijksmuseum tells no limit, so Artwall asks at most 4 times a second.",
    ),
    WIKIART_ID: Etiquette(
        Limits(per_minute=240, at_once=1, per_hour=400),
        "WikiArt allows 4 a second and 400 an hour with free keys.",
    ),
}


def etiquette_of(source_id: str) -> Etiquette:
    """Return what a source asks. Artwall knows it only for the sources it starts with."""
    return _KNOWN.get(source_id, UNKNOWN)


def is_known(source_id: str) -> bool:
    """Tell whether Artwall knows what this source asks."""
    return source_id in _KNOWN


def limits_of(source: Source) -> Limits:
    """Return the limits that the user set, or else what the source allows."""
    return source.limits or etiquette_of(source.id).limits


def pool_of(source_id: str, url: httpx.URL) -> str:
    """Return whose limit a request counts toward: its source's, or Wikimedia's."""
    if source_id == WIKIPEDIA_ID:
        return WIKIDATA  # It asks no other sites than those of Wikimedia.
    host = url.host.lower()
    if any(host == site or host.endswith(f".{site}") for site in _WIKIMEDIA_SITES):
        return WIKIDATA
    return source_id


def receives_contact(source: Source) -> bool:
    """Tell whether requests to the source carry the contact information."""
    etiquette = etiquette_of(source.id)
    return (
        etiquette.contact_in_user_agent
        or etiquette.contact_header is not None
        or (bool(source.header_name) and CONTACT_PLACE in source.header_value)
    )


def identifying_headers(source: Source, contact: str) -> dict[str, str]:
    """Return the headers that say who is asking, the way the source asks for it.

    Only for the servers of the source and of its pictures: anywhere else, Artwall is
    plain Artwall.
    """
    etiquette = etiquette_of(source.id)
    headers = {
        "User-Agent": f"Artwall/{__version__} ({contact})"
        if etiquette.contact_in_user_agent
        else PLAIN_USER_AGENT
    }
    if etiquette.contact_header:
        headers[etiquette.contact_header] = f"Artwall ({contact})"
    return headers


def extra_header(source: Source, contact: str) -> dict[str, str]:
    """Return the header that the user added, only for the servers of the source."""
    if not source.header_name:
        return {}
    return {source.header_name: source.header_value.replace(CONTACT_PLACE, contact)}
