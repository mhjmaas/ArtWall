"""Everything that makes Artwall a polite guest of the sources, shared by every
request: the turns, the answers that were kept, who to say is asking, the session at
WikiArt, and where the built-in sources are."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from weakref import WeakValueDictionary

import httpx

from artwall.lookup.asking.cache import AnswerCache
from artwall.lookup.asking.contact import ContactStore
from artwall.lookup.asking.etiquette import (
    PLAIN_USER_AGENT,
    WIKIDATA,
    etiquette_of,
    extra_header,
    identifying_headers,
    limits_of,
    pool_of,
)
from artwall.lookup.asking.pace import Pacer, Pacers
from artwall.lookup.sources.source import (
    WIKIART_ID,
    WIKIPEDIA_ID,
    Limits,
    Server,
    Source,
    WikidataSites,
    is_website,
    server_of,
    web_url,
)
from artwall.lookup.sources.source import WIKIDATA as WIKIDATA_SOURCE
from artwall.lookup.web.public_addresses import PublicOnly
from artwall.lookup.wikiart.hours import HourlyCount
from artwall.lookup.wikiart.sessions import Sessions


class Courtesy:
    """One for as long as Artwall runs, because the limits hold for all requests."""

    def __init__(
        self,
        data_dir: Path,
        wikidata: WikidataSites,
        wikiart: str = "",
        rijksmuseum: str = "",
        open_web: Callable[[], httpx.AsyncBaseTransport] = PublicOnly,
    ) -> None:
        self.answers = AnswerCache(data_dir)
        self.wikidata = wikidata
        self.wikiart = wikiart
        """Where WikiArt is. Without an address, it cannot be asked."""
        self.rijksmuseum = rijksmuseum
        """Where the Rijksmuseum is, in the same way."""
        self.sessions = Sessions()
        self.hours = HourlyCount(data_dir)
        """What WikiArt was asked in the last hour."""
        self.contact = ContactStore(data_dir)
        self.open_web = open_web
        """Makes what opens websites, which has to refuse the home network."""
        self._pacers = Pacers()
        self._asking: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    def one_at_a_time(self, what: str) -> asyncio.Lock:
        """Return a lock for something that is asked for and then kept, so that tasks
        that want the same at the same time ask for it once."""
        lock = self._asking.get(what)
        if lock is None:
            lock = self._asking[what] = asyncio.Lock()
        return lock

    def pacer(self, source: Source, url: httpx.URL) -> Pacer:
        """Return the turns that a request to the address waits for."""
        pool = pool_of(source.id, url)
        if pool == source.id:
            return self._pacers.get(pool, limits_of(source))
        # Another's limit, as its own source set it, or as the other allows.
        return self._pacers.existing(pool) or self._pacers.get(
            pool, etiquette_of(pool).limits
        )

    def pacer_of(self, service: str, limits: Limits) -> Pacer:
        """Return the turns of a service that is no source, such as Tavily."""
        return self._pacers.get(service, limits)

    def home(self, source: Source) -> set[Server]:
        """Return the servers of a source, which alone get to see its keys."""
        site = web_url(self.wikiart) if source.id == WIKIART_ID else None
        return source.servers() if site is None else {server_of(site)}

    def headers(self, source: Source, url: httpx.URL) -> dict[str, str]:
        """Return the headers that say who asks for the address.

        Only the servers of the source learn the contact, the one that is known to
        have its pictures, and for Wikidata and Wikipedia every Wikimedia site,
        because Wikimedia asks that of all of them.
        """
        if is_website(source.id) and pool_of(source.id, url) == WIKIDATA:
            # Whatever page led to it, Wikimedia wants to know who is asking.
            source = WIKIDATA_SOURCE
        server = server_of(url)
        own_site = server in source.servers() or (
            source.id in (WIKIDATA, WIKIPEDIA_ID)
            and pool_of(source.id, url) == WIKIDATA
        )
        if not own_site and server != etiquette_of(source.id).picture_server:
            return {"User-Agent": PLAIN_USER_AGENT}
        contact = self.contact.contact()
        headers = identifying_headers(source, contact)
        if own_site:
            headers |= extra_header(source, contact)
        return headers
