"""The settings of a metadata source, and the addresses that they lead to."""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import quote

import httpx

KEY_HEADER = "X-Api-Key"
"""Carries the key when no address has a place for it."""


@dataclass(frozen=True)
class FieldMapping:
    """Where a result has each detail: a field, a path, or a template with those.

    An empty one means that the source does not provide it.
    """

    title: str
    artist: str = ""
    year: str = ""
    style: str = ""
    description: str = ""
    tags: str = ""
    picture: str = ""
    link: str = ""


@dataclass(frozen=True)
class Limits:
    """How many requests a source takes."""

    per_minute: int
    at_once: int
    per_hour: int | None = None
    """None for a source that does not count the hour."""


@dataclass(frozen=True)
class Codes:
    """The two keys with which a user signs in to WikiArt."""

    # Never shown, so they stay out of logs and tracebacks too.
    access: str = field(repr=False)
    secret: str = field(repr=False)


@dataclass(frozen=True)
class Source:
    """One API to search for the details of artworks."""

    id: str
    name: str
    enabled: bool
    search_address: str
    """Has {query} where the words go, and may have {key}."""
    results_path: str
    """Where the answer lists the results. Empty when the answer is the list."""
    details_address: str
    """Has {id}, for a search that only answers with IDs. Otherwise empty."""
    fields: FieldMapping
    limits: Limits | None = None
    """None for what the source allows, as far as Artwall knows."""
    header_name: str = ""
    """An extra header that the source asks for, with its value. Empty for none."""
    header_value: str = ""
    """May have {contact}, for the contact information."""
    # Never shown, so it stays out of logs and tracebacks too.
    key: str | None = field(default=None, repr=False)
    codes: Codes | None = field(default=None, repr=False)
    """Only WikiArt has them, and it works only with them."""

    @property
    def built_in(self) -> bool:
        """Whether Artwall knows how to search it, so that it has nothing to set up."""
        return self.id in BUILT_IN_IDS

    @property
    def has_place_for_key(self) -> bool:
        """Whether an address says where the key goes, so that no header has it."""
        return "{key}" in self.search_address + self.details_address

    def search_url(self, words: str) -> str:
        """Return the address that searches for the words."""
        return self._filled(self.search_address, "{query}", words)

    def details_url(self, result_id: str) -> str:
        """Return the address of everything about one result."""
        return self._filled(self.details_address, "{id}", result_id)

    def _filled(self, address: str, place: str, value: str) -> str:
        filled = address.replace(place, quote(value, safe=""))
        return filled.replace("{key}", quote(self.key or "", safe=""))

    def servers(self) -> set[Server]:
        """Return the servers that get to see the key."""
        addresses = filter(None, (self.search_address, self.details_address))
        return {server_of(httpx.URL(address)) for address in addresses}


def web_url(text: str) -> httpx.URL | None:
    """Read a complete http or https address, or return nothing."""
    try:
        url = httpx.URL(text)
        # The name of the server is only decoded, and checked, when it is read.
        usable = url.scheme in ("http", "https") and bool(url.host)
    except (httpx.InvalidURL, ValueError):
        return None
    return url if usable and (url.port is None or 0 < url.port < 65_536) else None


Server = tuple[str, str, int | None]
"""The scheme, host, and port of an address, without a port that goes without saying."""


def server_of(url: httpx.URL) -> Server:
    """Return what makes two addresses belong to the same server."""
    return url.scheme, url.host, url.port


WIKIDATA_ID = "wikidata"
WIKIDATA = Source(
    id=WIKIDATA_ID,
    name="Wikidata",
    enabled=True,
    search_address="",
    results_path="",
    details_address="",
    # What Artwall makes of each work that Wikidata answers with.
    fields=FieldMapping(
        title="title",
        artist="artist",
        year="year",
        style="style",
        tags="tags",
        picture="picture",
        link="link",
    ),
)
"""Built in: always first, and only switched on or off, or paced."""

WIKIART_ID = "wikiart"
WIKIART = Source(
    id=WIKIART_ID,
    name="WikiArt",
    enabled=False,
    search_address="",
    results_path="",
    details_address="",
    # What Artwall makes of each work that WikiArt answers with.
    fields=FieldMapping(
        title="title",
        artist="artist",
        year="year",
        style="style",
        description="description",
        tags="tags",
        picture="picture",
        link="link",
    ),
)
"""Built in: off until the user gives the keys that WikiArt gave them."""

WIKIPEDIA_ID = "wikipedia"
WIKIPEDIA = Source(
    id=WIKIPEDIA_ID,
    name="Wikipedia",
    enabled=True,
    search_address="",
    results_path="",
    details_address="",
    # What Artwall makes of each article, with the facts from Wikidata.
    fields=FieldMapping(
        title="title",
        artist="artist",
        year="year",
        style="style",
        description="description",
        tags="tags",
        picture="picture",
        link="link",
    ),
)
"""Built in: mainly for better descriptions of works that another source knows."""

RIJKSMUSEUM_ID = "rijksmuseum"
RIJKSMUSEUM = Source(
    id=RIJKSMUSEUM_ID,
    name="Rijksmuseum",
    enabled=True,
    search_address="",
    results_path="",
    details_address="",
    # What Artwall makes of each work that the museum answers with.
    fields=FieldMapping(
        title="title",
        artist="artist",
        year="year",
        description="description",
        tags="tags",
        picture="picture",
        link="link",
    ),
)
"""Built in, because its search takes a title and an artist apart, and its answers have
every text in several languages. No mapping can tell that."""

BUILT_IN_IDS = (WIKIDATA_ID, RIJKSMUSEUM_ID, WIKIART_ID, WIKIPEDIA_ID)


WEBSITE = "web:"
"""How the ID of a website starts, which a search of the web found. It is followed by
its name, and it is no source that a user has."""


def is_website(source_id: str) -> bool:
    """Tell whether a source is a website that a search of the web found."""
    return source_id.startswith(WEBSITE)


@dataclass(frozen=True)
class WikidataSites:
    """Where Wikidata, the pictures of Wikimedia Commons, and Wikipedia are."""

    wikidata: str
    commons: str
    wikipedia: str
    """Has {language} for the language of a Wikipedia, such as en."""


THE_MET_ID = "the-met"
"""Artwall knows how this one tells that it does not share the picture of a work."""

CLEVELAND_ID = "cleveland-museum-of-art"
"""Artwall tidies the artists of this one, which come with where and when they lived."""

STARTING_SOURCES = (
    Source(
        id="art-institute-of-chicago",
        name="Art Institute of Chicago",
        enabled=True,
        search_address="https://api.artic.edu/api/v1/artworks/search?q={query}"
        "&limit=10&fields=id,title,artist_title,date_start,style_title,"
        "description,term_titles,image_id",
        results_path="data",
        details_address="",
        fields=FieldMapping(
            title="title",
            artist="artist_title",
            year="date_start",
            style="style_title",
            description="description",
            tags="term_titles",
            picture="https://www.artic.edu/iiif/2/{image_id}/full/843,/0/default.jpg",
            link="https://www.artic.edu/artworks/{id}",
        ),
    ),
    Source(
        id=THE_MET_ID,
        name="The Met",
        enabled=True,
        search_address="https://collectionapi.metmuseum.org/public/collection/"
        "v1.1/search?q={query}&limit=10",
        results_path="objectIDs",
        details_address="https://collectionapi.metmuseum.org/public/collection/"
        "v1/objects/{id}",
        fields=FieldMapping(
            title="title",
            artist="artistDisplayName",
            year="objectBeginDate",
            tags="tags[].term",
            picture="primaryImageSmall",
            link="objectURL",
        ),
    ),
    Source(
        id=CLEVELAND_ID,
        name="Cleveland Museum of Art",
        enabled=True,
        search_address="https://openaccess-api.clevelandart.org/api/artworks/"
        "?q={query}&limit=10&fields=title,creators,creation_date_earliest,"
        "description,images,url",
        results_path="data",
        details_address="",
        fields=FieldMapping(
            title="title",
            artist="creators[].description",
            year="creation_date_earliest",
            description="description",
            picture="images.web.url",
            link="url",
        ),
    ),
)
"""What a user starts with, to change or remove like any other source."""
