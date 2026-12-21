"""Everything that makes Artwall a polite guest of the sources, shared by every
request: the turns, the answers that were kept, who to say is asking, and where
Wikidata is."""

from __future__ import annotations

from pathlib import Path

import httpx

from artwall.lookup.cache import AnswerCache
from artwall.lookup.contact import ContactStore
from artwall.lookup.etiquette import (
    PLAIN_USER_AGENT,
    WIKIDATA,
    etiquette_of,
    identifying_headers,
    limits_of,
    pool_of,
)
from artwall.lookup.pace import Pacer, Pacers
from artwall.lookup.source import Source, WikidataSites, server_of


class Courtesy:
    """One for as long as Artwall runs, because the limits hold for all requests."""

    def __init__(self, data_dir: Path, wikidata: WikidataSites) -> None:
        self.answers = AnswerCache(data_dir)
        self.wikidata = wikidata
        self.contact = ContactStore(data_dir)
        self._pacers = Pacers()

    def pacer(self, source: Source, url: httpx.URL) -> Pacer:
        """Return the turns that a request to the address waits for."""
        pool = pool_of(source.id, url)
        if pool == source.id:
            return self._pacers.get(pool, limits_of(source))
        # Another's limit, as its own source set it, or as the other allows.
        return self._pacers.existing(pool) or self._pacers.get(
            pool, etiquette_of(pool).limits
        )

    def headers(self, source: Source, url: httpx.URL) -> dict[str, str]:
        """Return the headers that say who asks for the address.

        Only the servers of the source learn the contact, and for Wikidata every
        Wikimedia site, because Wikimedia asks that of all of them.
        """
        own_site = server_of(url) in source.servers() or (
            source.id == WIKIDATA and pool_of(source.id, url) == WIKIDATA
        )
        if not own_site:
            return {"User-Agent": PLAIN_USER_AGENT}
        return identifying_headers(source, self.contact.contact())
