"""Websites as sources of their own, so that they are asked, compared, and named like
any other: different ones at the same time, and one after the other within a site."""

from __future__ import annotations

import httpx

from artwall.lookup.sources.settings import blank
from artwall.lookup.sources.source import WEBSITE, Source, web_url

_SHARED = frozenset("ac co com edu gov net or org".split())
"""What stands before the country in names such as gallery.co.uk."""


def site_of(address: str) -> str:
    """Return the name of the website of an address, or "" when it is none."""
    url = web_url(address)
    return "" if url is None else _name_of(url)


def _name_of(url: httpx.URL) -> str:
    return url.host.lower().removeprefix("www.").rstrip(".")


def website(site: str) -> Source:
    """Return a website as a source."""
    return blank(f"{WEBSITE}{site}", site)


def same_site(one: str, other: str) -> bool:
    """Tell whether two names belong to the same website, also as parts of it, such as
    nl.pinterest.com and fr.pinterest.com."""
    return _owner_of(one) == _owner_of(other)


def _owner_of(site: str) -> str:
    """Return the part of a name that somebody registered, as far as its form tells:
    art.salon, or gallery.co.uk."""
    labels = site.split(".")
    if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in _SHARED:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])
