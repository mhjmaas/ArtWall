"""The Art Institute of Chicago, The Met, and the Cleveland Museum of Art on this
computer: their search by artist, as they answered on 2026-12-21 and 2026-12-22."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from artwall.lookup.sources.source import STARTING_SOURCES, Source

CHICAGO, THE_MET, CLEVELAND = STARTING_SOURCES
CHICAGO_SEARCH = "/api/v1/artworks/search"
MET_SEARCH = "/public/collection/v1.1/search"
MET_WORK = "/public/collection/v1/objects/"
CLEVELAND_SEARCH = "/api/artworks/"


@dataclass
class Museums:
    """Answers from the works, which are (title, artist) by number."""

    base: str
    works: dict[int, tuple[str, str]] = field(default_factory=dict)
    requests: list[dict[str, Any]] = field(default_factory=list)
    broken: set[int] = field(default_factory=set)
    """The works whose details cannot be had."""

    def asked_for(self, path: str) -> list[dict[str, Any]]:
        """Return the requests to paths that start so."""
        return [one for one in self.requests if one["path"].startswith(path)]

    def moved_here(self, source: Source) -> Source:
        """Return one of the sources with its addresses on this computer."""

        def here(address: str) -> str:
            return address and self.base + "/" + address.split("/", 3)[3]

        return replace(
            source,
            search_address=here(source.search_address),
            details_address=here(source.details_address),
            fields=replace(source.fields, picture=f"{self.base}/pictures/{{id}}.jpg"),
        )

    def answer(self, path: str, query: dict[str, str]) -> tuple[int, Any]:
        """Return the status and the JSON for a request."""
        limit = int(query.get("limit", "10"))
        if path == CHICAGO_SEARCH:
            words = query.get("query[match_phrase][artist_title]", "")
            found = self._by(words)
            start = (int(query.get("page", "1")) - 1) * limit
            return 200, {
                "pagination": {"total": len(found)},
                "data": [
                    {
                        "id": number,
                        "title": self.works[number][0],
                        "artist_title": self.works[number][1],
                    }
                    for number in found[start : start + limit]
                ],
            }
        if path == MET_SEARCH:
            found = self._by(query["q"]) if "artistOrCulture" in query else []
            start = int(query.get("offset", "0"))
            return 200, {
                "total": len(found),
                "objectIDs": found[start : start + limit] or None,
            }
        if path.startswith(MET_WORK):
            number = int(path.removeprefix(MET_WORK))
            if number in self.broken:
                return 500, {}
            title, artist = self.works[number]
            return 200, {
                "objectID": number,
                "id": number,
                "title": title,
                "artistDisplayName": artist,
            }
        if path == CLEVELAND_SEARCH:
            found = self._by(query.get("artists", "")) or self._called(query.get("q"))
            start = int(query.get("skip", "0"))
            return 200, {
                "info": {"total": len(found)},
                "data": [
                    {
                        "id": number,
                        "title": self.works[number][0],
                        "creators": [_creator(self.works[number][1])],
                        "creation_date_earliest": 1874,
                        "url": f"https://clevelandart.org/art/{number}",
                    }
                    for number in found[start : start + limit]
                ],
            }
        return 404, {}

    def _called(self, words: str | None) -> list[int]:
        """Return the works with one of the words in their title."""
        return [
            number
            for number, (title, _) in self.works.items()
            if any(word in title.lower() for word in (words or "").lower().split())
        ]

    def _by(self, words: str) -> list[int]:
        """Return the works by artists whose names have the words."""
        return [
            number
            for number, (_, artist) in self.works.items()
            if words and words.lower() in artist.lower()
        ]


def _creator(artist: str) -> dict[str, Any]:
    """Return an artist as Cleveland tells about one."""
    name = artist.removeprefix("After ")
    return {
        "description": f"{name} (British, 1839–1899)",
        "qualifier": "after" if artist != name else None,
        "role": "artist",
    }


@contextmanager
def open_museums() -> Iterator[Museums]:
    """Run the museums on one server."""
    museums = Museums("")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            address = urlsplit(self.path)
            query = {name: one[0] for name, one in parse_qs(address.query).items()}
            museums.requests.append({"path": address.path, "query": query})
            status, answer = museums.answer(address.path, query)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    museums.base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    try:
        yield museums
    finally:
        server.shutdown()
        server.server_close()
