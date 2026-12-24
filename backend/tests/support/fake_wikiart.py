"""WikiArt on this computer, so that tests never call it.

It answers as WikiArt did on 2026-12-21: a search knows no style and no page, the
details write the artist's name the other way round, and wrong keys come back in the
error. Unlike WikiArt, it refuses a request without its session, so that tests see
whether Artwall sends it.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

from PIL import Image

ACCESS = "access-c0de/1"
SECRET = "secret-c0de+2"
LOGIN = "/en/Api/2/login"
SEARCH = "/en/api/2/PaintingSearch"
DETAILS = "/en/api/2/Painting"
BY_ARTIST = "/en/api/2/PaintingsByArtist"
PAGE_SIZE = 60


def painting(
    number: int,
    title: str,
    artist: str,
    year: int | None = None,
    **details: object,
) -> dict[str, Any]:
    """Return everything that WikiArt has about a painting."""
    first, _, last = artist.rpartition(" ")
    artist_url = artist.lower().replace(" ", "-")
    return {
        "id": f"57{number:04d}",
        "title": title,
        "artistName": artist,
        "turnedName": f"{last} {first} ",
        "artistUrl": artist_url,
        "artistId": f"id-of-{artist_url}",
        "completitionYear": year,
        "url": f"{title.lower().replace(' ', '-')}-{year}",
        "styles": [],
        "genres": [],
        "tags": [],
        "description": "",
        **details,
    }


YELLOW_COW = painting(
    1,
    "The Yellow Cow",
    "Franz Marc",
    1911,
    styles=["Expressionism"],
    genres=["animal painting"],
    tags=["animals", "houses-and-buildings", "Animals", "self-portrait"],
    description=(
        "[i]The Yellow Cow[/i] (1911) shows his mature style, unlike"
        " [url href=https://www.wikiart.org/en/franz-marc/deer-at-dusk-1909][i]Deer"
        " at Dusk[/i][/url]. He wrote [sic] about it."
    ),
)
COWS = painting(2, "Cows, Yellow-Red-Green", "Franz Marc", 1912)
RED_COW = painting(3, "The Yellow and the Red Cow", "Franz Marc", 1911)
PORT = painting(4, "Port of La Rochelle", "Paul Signac", 1921, styles=["Pointillism"])


@dataclass
class WikiArt:
    """Answers from its paintings, and remembers what it was asked."""

    base: str
    paintings: list[dict[str, Any]] = field(default_factory=list)
    requests: list[dict[str, Any]] = field(default_factory=list)
    sessions: list[str] = field(default_factory=list)
    """Every session that it gave. Only those in valid still work."""
    valid: set[str] = field(default_factory=set)
    broken: set[str] = field(default_factory=set)
    """The paths that answer with an error."""
    busy: bool = False
    slow_login: float = 0
    refuses_all: bool = False
    """Accepts no keys any more."""
    gives_dead_sessions: bool = False
    """Signs in, and refuses the new session as well."""
    limit_reached: bool = False
    """Answers everything, also signing in, as once its limit is reached."""
    blocks_all: bool = False
    """Answers as a firewall does, before WikiArt itself."""
    pictures: dict[str, bytes] = field(default_factory=dict)
    """The pictures of works, by ID. Others all look the same."""
    repeats_keys: bool = False
    """Puts the keys and the session into its answers."""

    @property
    def asked(self) -> list[str]:
        """What it was asked, such as login, PaintingSearch, or Painting."""
        return [one["path"].rpartition("/")[2] for one in self.requests]

    def asked_for(self, path: str) -> list[dict[str, Any]]:
        """Return the requests to one path."""
        return [one for one in self.requests if one["path"] == path]

    def answer(self, path: str, query: dict[str, list[str]]) -> tuple[int, Any]:
        """Return the status and the JSON for a request."""
        if self.blocks_all:
            return 403, {}
        if self.busy:
            return 429, {}
        if self.limit_reached:
            message = "Free API limit exceeded"
            return 500, {"Exception": {"Message": message}, "Status": 500}
        if path in self.broken:
            return 500, {"Exception": {"Message": "Object reference not set."}}
        if path == LOGIN:
            time.sleep(self.slow_login)
            access, secret = query["accessCode"][0], query["secretCode"][0]
            if self.refuses_all or (access, secret) != (ACCESS, SECRET):
                message = f"Invalid Api/Secret combination: {access} - {secret}"
                return 500, {"Exception": {"Message": message}, "Status": 500}
            self.sessions.append(f"session-key-{len(self.sessions) + 1}")
            if not self.gives_dead_sessions:
                self.valid.add(self.sessions[-1])
            return 200, {
                "SessionKey": self.sessions[-1],
                "MaxRequestsPerHour": 400,
                "MaxSessionsPerHour": 10,
            }
        session = query.get("authSessionKey", [""])[0]
        if session not in self.valid:
            return 403, {}
        if path == SEARCH:
            words = query["term"][0].lower().split()
            found = [
                self._short(one)
                for one in self.paintings
                if all(
                    word in f"{one['title']} {one['artistName']}".lower()
                    for word in words
                )
            ]
            answer: dict[str, Any] = {"data": found, "hasMore": False}
        elif path == BY_ARTIST:
            by_artist = self._by_artist(query)
            if by_artist is None:
                return 500, {"Exception": {"Message": "Padding is invalid."}}
            answer = by_artist
        elif path == DETAILS:
            [one] = [one for one in self.paintings if one["id"] == query["id"][0]]
            answer = {**one, "image": self._image(one), "artistName": one["turnedName"]}
        else:
            return 404, {}
        if self.repeats_keys:
            told = f"{ACCESS} {SECRET} {session}"
            answer = {**answer, "asked": told, "description": f"By {told}"}
        return 200, answer

    def _by_artist(self, query: dict[str, list[str]]) -> dict[str, Any] | None:
        """Return a page of an artist's works, or None for a token that is none."""
        works = [one for one in self.paintings if one["artistId"] == query["id"][0]]
        token = query.get("paginationToken", [""])[0]
        start = 0
        if token:
            if not token.startswith("page+/"):
                return None
            start = int(token.removeprefix("page+/")) * PAGE_SIZE
        end = start + PAGE_SIZE
        return {
            "data": [self._short(one) for one in works[start:end]],
            "hasMore": end < len(works),
            # Encoded already, as WikiArt sends it.
            "paginationToken": quote(f"page+/{end // PAGE_SIZE}", safe="").lower(),
        }

    def _image(self, one: dict[str, Any]) -> str:
        return f"{self.base}/images/{one['id']}.jpg!Blog.jpg"

    def _short(self, one: dict[str, Any]) -> dict[str, Any]:
        names = (
            "id",
            "title",
            "artistName",
            "artistUrl",
            "artistId",
            "completitionYear",
        )
        return {
            **{name: one[name] for name in names},
            "url": None,
            "image": self._image(one),
        }


def _picture() -> bytes:
    content = BytesIO()
    Image.new("RGB", (500, 400), (200, 170, 40)).save(content, format="JPEG")
    return content.getvalue()


@contextmanager
def open_wikiart() -> Iterator[WikiArt]:
    """Run WikiArt, with a few paintings."""
    wikiart = WikiArt("", paintings=[COWS, RED_COW, YELLOW_COW, PORT])

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            address = urlsplit(self.path)
            query = parse_qs(address.query)
            wikiart.requests.append({"path": address.path, "query": query})
            if address.path.startswith("/images/"):
                work_id = address.path.rpartition("/")[2].partition(".")[0]
                status, body = 200, wikiart.pictures.get(work_id) or _picture()
            else:
                status, answer = wikiart.answer(address.path, query)
                body = json.dumps(answer).encode()
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    wikiart.base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    try:
        yield wikiart
    finally:
        server.shutdown()
        server.server_close()
