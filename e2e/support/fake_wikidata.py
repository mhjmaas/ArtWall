"""Wikidata, Wikimedia Commons, and Wikipedia on this computer, so that browser
tests never call them. The same as the one of the backend's tests.

It searches like Wikidata in the ways that Artwall relies on: every word has to be
in a label or a description, in any language, and haswbstatement keeps only items
with one of the given statements.
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from PIL import Image

PAINTING = "Q3305213"
PRINT = "Q11060274"
HUMAN = "Q5"


def item_id(value: str) -> dict[str, Any]:
    """Return a statement that refers to another item."""
    return {"mainsnak": {"datavalue": {"value": {"id": value}}}}


def text_value(value: str) -> dict[str, Any]:
    """Return a statement with a text, such as the name of a file."""
    return {"mainsnak": {"datavalue": {"value": value}}}


def time_value(time: str, precision: int = 9) -> dict[str, Any]:
    """Return a statement with a point in time. A precision of 9 is a year."""
    return {
        "mainsnak": {"datavalue": {"value": {"time": time, "precision": precision}}}
    }


def work(
    labels: dict[str, str],
    *,
    kind: str = PAINTING,
    description: str = "",
    **claims: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return an item, with its statements by property, such as P170=[...]."""
    return {
        "labels": {
            language: {"language": language, "value": value}
            for language, value in labels.items()
        },
        "descriptions": {"en": {"language": "en", "value": description}}
        if description
        else {},
        "claims": {"P31": [item_id(kind)], **claims},
    }


def name(english: str, **others: str) -> dict[str, Any]:
    """Return an item that is only referred to, such as an artist or a movement, with
    its names in other languages."""
    return work({"en": english, **others}, kind=HUMAN)


BEDROOM = work(
    {"en": "The Bedroom", "fr": "La Chambre à coucher"},
    description="painting by Vincent van Gogh",
    P170=[item_id("Q5582")],
    P571=[time_value("+1888-10-00T00:00:00Z", 10)],
    P135=[item_id("Q166713")],
    P136=[item_id("Q1047337")],
    P180=[item_id("Q42177"), item_id("Q1047337")],
    P18=[text_value("Vincent van Gogh - De slaapkamer - Google Art Project.jpg")],
)
YELLOW_COW = work(
    {"de": "Die gelbe Kuh"},
    description="painting by Franz Marc",
    P170=[item_id("Q44054")],
    P571=[time_value("+1911-00-00T00:00:00Z")],
)
NAMES = {
    "Q5582": name("Vincent van Gogh"),
    "Q44054": name("Franz Marc"),
    "Q166713": name("Post-Impressionism"),
    "Q1047337": name("interior view"),
    "Q42177": name("bed"),
}


@dataclass
class Wikidata:
    """Answers from its items, and remembers what it was asked."""

    base: str
    items: dict[str, dict[str, Any]] = field(default_factory=dict)
    requests: list[dict[str, Any]] = field(default_factory=list)
    broken: bool = False
    """Answers every request to the API with an error, as Wikidata can."""

    articles: dict[str, dict[str, tuple[str, str]]] = field(default_factory=dict)
    """What Wikipedia has, by language and title: the item that each article is about,
    and its text."""
    wikipedia_broken: bool = False

    @property
    def actions(self) -> list[str]:
        """What each request to the API asked for, such as query or wbgetentities."""
        return [
            one["query"].get("action", [""])[0]
            for one in self.requests
            if one["path"] == "/w/api.php"
        ]

    def search(self, words: str) -> list[str]:
        """Return the IDs of the items that a full-text search finds."""
        kinds = re.findall(r"P31=(Q\d+)", words)
        wanted = re.sub(r"haswbstatement:\S+", "", words).lower().split()
        found = []
        for item_id_, item in self.items.items():
            texts = [*item["labels"].values(), *item["descriptions"].values()]
            text = " ".join(one["value"] for one in texts).lower()
            kind = item["claims"]["P31"][0]["mainsnak"]["datavalue"]["value"]["id"]
            if all(word in text for word in wanted) and (not kinds or kind in kinds):
                found.append(item_id_)
        return found

    def answer(self, query: dict[str, list[str]]) -> dict[str, Any]:
        """Answer a request to the API."""
        action = query.get("action", [""])[0]
        if self.broken:
            return {"error": {"code": "internal_api_error", "info": "Broken."}}
        if action == "query" and query.get("list") == ["search"]:
            limit = int(query.get("srlimit", ["10"])[0])
            found = self.search(query["srsearch"][0])[:limit]
            return {"query": {"search": [{"title": one} for one in found]}}
        if action == "wbgetentities":
            props = query.get("props", ["labels|claims"])[0].split("|")
            return {
                "entities": {
                    one: {
                        "id": one,
                        **{
                            prop: value
                            for prop, value in self.items[one].items()
                            if prop in props
                        },
                    }
                    if one in self.items
                    else {"id": one, "missing": ""}
                    for one in query["ids"][0].split("|")
                }
            }
        return {"error": {"code": "badvalue", "info": "Unknown request."}}

    def wikipedia(self, language: str, query: dict[str, list[str]]) -> dict[str, Any]:
        """Answer a request to the Wikipedia in a language."""
        if self.wikipedia_broken:
            return {"error": {"code": "internal_api_error", "info": "Broken."}}
        articles = self.articles.get(language, {})
        intro = "exintro" in query
        if "gsrsearch" in query:
            words = query["gsrsearch"][0].lower().split()
            titles = [
                title
                for title, (_, text) in articles.items()
                if all(word in f"{title} {text}".lower() for word in words)
            ]
        else:
            titles = query["titles"][0].split("|")
        pages = []
        for place, title in enumerate(titles, start=1):
            if title not in articles:
                pages.append({"title": title, "missing": True})
                continue
            item, text = articles[title]
            pages.append(
                {
                    "title": title,
                    "index": place,
                    "extract": text.split("\n==")[0] if intro else text,
                    "pageprops": {"wikibase_item": item},
                }
            )
        # Without a page, there is no query. They come in the order of their IDs.
        return {"query": {"pages": pages[::-1]}} if pages else {"batchcomplete": True}


def picture() -> bytes:
    """Return a picture, as Commons sends it."""
    content = BytesIO()
    Image.new("RGB", (500, 400), (200, 170, 40)).save(content, format="JPEG")
    return content.getvalue()


@contextmanager
def open_wikidata() -> Iterator[Wikidata]:
    """Run Wikidata and Commons on one server, with the bedroom and the yellow cow."""
    wikidata = Wikidata("", items={"Q1": BEDROOM, "Q2": YELLOW_COW, **NAMES})

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            address = urlsplit(self.path)
            query = parse_qs(address.query)
            wikidata.requests.append(
                {
                    "path": unquote(address.path),
                    "query": query,
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                }
            )
            if address.path == "/w/api.php":
                body = json.dumps(wikidata.answer(query)).encode()
            elif wiki := re.fullmatch(r"/(\w\w)\.wikipedia/w/api\.php", address.path):
                body = json.dumps(wikidata.wikipedia(wiki[1], query)).encode()
            elif address.path.startswith("/wiki/Special:FilePath/"):
                body = picture()
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    wikidata.base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    try:
        yield wikidata
    finally:
        server.shutdown()
        server.server_close()
