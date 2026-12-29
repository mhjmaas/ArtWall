"""The Rijksmuseum on this computer, as it answered on 2026-12-23."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

SEARCH = "/search/collection"
PAGE_SIZE = 100
_SKOS = "http://www.w3.org/2004/02/skos/core#"


@dataclass(frozen=True)
class Work:
    """What the museum has of a work."""

    title: str
    artist: str
    kind: str = "painting"
    aliases: tuple[str, ...] = ()
    more: dict[str, Any] = field(default_factory=dict)
    """What its details have besides or instead of the title and the artist."""


@dataclass
class Rijksmuseum:
    """Answers from the works by number."""

    base: str = ""
    works: dict[int, Work] = field(default_factory=dict)
    broken: set[int] = field(default_factory=set)
    """The works whose details cannot be had."""
    pictures: dict[int, bytes] = field(default_factory=dict)
    """The pictures that can be fetched here."""
    answers_oddly: bool = False
    searches: list[dict[str, str]] = field(default_factory=list)
    details: list[int] = field(default_factory=list)

    def answer(self, path: str, query: dict[str, str]) -> tuple[int, Any]:
        """Return the status and the JSON for a request."""
        if self.answers_oddly:
            return 200, {"message": "Maintenance"}
        if path == SEARCH:
            self.searches.append(query)
            found = [one for one in self.works if self._has(one, query)]
            page: dict[str, Any] = {"partOf": {"totalItems": len(found)}}
            page["orderedItems"] = [
                {"id": f"https://id.rijksmuseum.nl/{one}", "type": "HumanMadeObject"}
                for one in found[:PAGE_SIZE]
            ]
            return 200, page
        number = int(path.strip("/"))
        self.details.append(number)
        if number in self.broken or query != {"_profile": "edm-framed"}:
            return 500, {}
        return 200, self._told(number)

    def _has(self, number: int, query: dict[str, str]) -> bool:
        """Tell whether a work has every word of each thing that is asked for."""
        work = self.works[number]
        if "objectNumber" in query:
            return query["objectNumber"] == str(number)
        has = {"title": work.title, "creator": work.artist, "type": work.kind}
        return all(
            set(words.lower().split()) <= set(has[name].lower().split())
            for name, words in query.items()
        )

    def _told(self, number: int) -> dict[str, Any]:
        work = self.works[number]
        pictures = self.base if number in self.pictures else "https://iiif.example"
        return {
            "id": f"https://id.rijksmuseum.nl/{number}#aggregation",
            "aggregatedCHO": {
                "title": {"en": work.title},
                "creator": [person(work.artist, *work.aliases)],
                **work.more,
            },
            "isShownBy": {"id": f"{pictures}/{number}/full/max/0/a.jpg"},
            "isShownAt": {
                "id": f"https://www.rijksmuseum.nl/nl/collectie/object/{number}"
            },
        }


def person(name: str, *aliases: str) -> dict[str, Any]:
    """Return a person, as an artist or as whom a work shows."""
    return {
        "type": "edm:Agent",
        _SKOS + "prefLabel": [text("en", name), text("nl", name)],
        _SKOS + "altLabel": [text("nl", alias) for alias in aliases],
    }


def concept(language: str, name: str) -> dict[str, Any]:
    """Return a thing that a work shows."""
    return {"type": _SKOS + "Concept", _SKOS + "prefLabel": text(language, name)}


def text(language: str, value: str) -> dict[str, str]:
    """Return a text with its language."""
    return {"@language": language, "@value": value}


@contextmanager
def open_rijksmuseum() -> Iterator[Rijksmuseum]:
    """Run the museum on a server."""
    museum = Rijksmuseum()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            address = urlsplit(self.path)
            query = {name: one[0] for name, one in parse_qs(address.query).items()}
            if address.path.endswith("/full/!843,843/0/a.jpg"):
                status, body = 200, museum.pictures[int(address.path.split("/")[1])]
            else:
                status, answer = museum.answer(address.path, query)
                body = json.dumps(answer).encode()
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    museum.base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    try:
        yield museum
    finally:
        server.shutdown()
        server.server_close()
