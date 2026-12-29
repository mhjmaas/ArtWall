"""Wikidata, Wikimedia Commons, and Wikipedia on this computer, so that tests never
call them.

It searches like Wikidata in the ways that Artwall relies on: every word has to be
in a label or a description, in any language, and haswbstatement keeps only items
with one of the given statements.
"""

from __future__ import annotations

import gzip
import json
import re
import threading
import time
from collections.abc import Callable, Iterator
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


def in_wikipedia(item: dict[str, Any], **titles: str) -> dict[str, Any]:
    """Return an item with the titles of the articles about it, by language."""
    links = {
        f"{language}wiki": {"site": f"{language}wiki", "title": title}
        for language, title in titles.items()
    }
    return {**item, "sitelinks": links}


def name(english: str, **others: str) -> dict[str, Any]:
    """Return an item that is only referred to, such as an artist or a movement, with
    its names in other languages. That for all languages is mul."""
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


def wikipedia_at(base: str) -> str:
    """Return where Wikipedia is on the server with this address."""
    return f"{base}/{{language}}.wikipedia"


@dataclass
class Wikidata:
    """Answers from its items, and remembers what it was asked."""

    base: str
    items: dict[str, dict[str, Any]] = field(default_factory=dict)
    requests: list[dict[str, Any]] = field(default_factory=list)
    broken: bool = False
    """Answers every request to the API with an error, as Wikidata can."""
    busy_searches: int = 0
    """How many searches it answers with being too busy, with status 200."""
    pictures: dict[str, bytes] = field(default_factory=dict)
    """What Commons has, by the name of the file. Others all look the same."""

    articles: dict[str, dict[str, tuple[str, str]]] = field(default_factory=dict)
    """What Wikipedia has, by language and title: the item that each article is about,
    and its text."""
    wikipedia_broken: bool = False
    wikipedias_broken: set[str] = field(default_factory=set)
    """The languages of those that answer with an error while others do not."""
    before_answering: Callable[[dict[str, Any]], None] = lambda _: None
    """Hears of each request, and can hold its answer."""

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
        creators = re.findall(r"P170=(Q\d+)", words)
        numbers = re.findall(r"(P4610|P3634|P6002)=([^\s|]+)", words)
        wanted = re.sub(r"haswbstatement:\S+", "", words).lower().split()
        found = []
        for item_id_, item in self.items.items():
            texts = [*item["labels"].values(), *item["descriptions"].values()]
            text = " ".join(one["value"] for one in texts).lower()
            kind = item["claims"]["P31"][0]["mainsnak"]["datavalue"]["value"]["id"]
            by = [
                one["mainsnak"]["datavalue"]["value"]["id"]
                for one in item["claims"].get("P170", [])
                if "datavalue" in one["mainsnak"]
            ]
            if (
                all(word in text for word in wanted)
                and (not kinds or kind in kinds)
                and (not creators or set(creators) & set(by))
                and (
                    not numbers
                    or any(
                        text_value(number) in item["claims"].get(prop, [])
                        for prop, number in numbers
                    )
                )
            ):
                found.append(item_id_)
        return found

    def named(self, words: str) -> list[dict[str, Any]]:
        """Return the items whose name or alias starts with the words."""
        found = []
        for item_id_, item in self.items.items():
            names = [one["value"] for one in item["labels"].values()]
            for text in [*names, *item.get("aliases", [])]:
                if text.lower().startswith(words.lower()):
                    match = {"type": "label", "language": "en", "text": text}
                    found.append({"id": item_id_, "label": names[0], "match": match})
                    break
        return found

    def about(self, site: str, titles: list[str]) -> dict[str, Any]:
        """Return the items of articles, as it answers by their titles."""
        by_title = {
            link["title"]: (item_id_, link)
            for item_id_, item in self.items.items()
            if (link := item.get("sitelinks", {}).get(site))
        }
        found: dict[str, Any] = {}
        for place, title in enumerate(titles, start=1):
            if title in by_title:
                item_id_, link = by_title[title]
                found[item_id_] = {"id": item_id_, "sitelinks": {site: link}}
            else:
                found[f"-{place}"] = {"site": site, "title": title, "missing": ""}
        return found

    def answer(self, query: dict[str, list[str]]) -> dict[str, Any]:
        """Answer a request to the API."""
        action = query.get("action", [""])[0]
        if self.broken:
            return {"error": {"code": "internal_api_error", "info": "Broken."}}
        if action == "query" and query.get("list") == ["search"]:
            if self.busy_searches:
                self.busy_searches -= 1
                return {"error": {"code": "cirrussearch-too-busy-error", "info": ""}}
            limit = int(query.get("srlimit", ["10"])[0])
            start = int(query.get("sroffset", ["0"])[0])
            found = self.search(query["srsearch"][0])
            return {
                "query": {
                    "searchinfo": {"totalhits": len(found)},
                    "search": [{"title": one} for one in found[start : start + limit]],
                }
            }
        if action == "wbsearchentities":
            limit = int(query.get("limit", ["7"])[0])
            return {"search": self.named(query["search"][0])[:limit]}
        if action == "wbgetentities":
            props = query.get("props", ["labels|claims"])[0].split("|")
            wikis = query.get("sitefilter", [""])[0].split("|")
            if "titles" in query:
                [site], titles = query["sites"], query["titles"][0].split("|")
                return {"entities": self.about(site, titles)}
            return {
                "entities": {
                    one: {
                        "id": one,
                        **{
                            prop: {
                                wiki: link
                                for wiki, link in value.items()
                                if wikis == [""] or wiki in wikis
                            }
                            if prop == "sitelinks"
                            else value
                            for prop, value in self.items[one].items()
                            if prop in props or prop == "id"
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
        if self.wikipedia_broken or language in self.wikipedias_broken:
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
            request = {
                "path": unquote(address.path),
                "query": query,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "at": time.monotonic(),
            }
            wikidata.requests.append(request)
            wikidata.before_answering(request)
            if address.path == "/w/api.php":
                body = json.dumps(wikidata.answer(query)).encode()
            elif wiki := re.fullmatch(r"/(\w\w)\.wikipedia/w/api\.php", address.path):
                body = json.dumps(wikidata.wikipedia(wiki[1], query)).encode()
            elif address.path.startswith("/wiki/Special:FilePath/"):
                file = unquote(address.path).rpartition("/")[2]
                body = wikidata.pictures.get(file) or picture()
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            if self.headers["Accept-Encoding"] == "gzip":
                body = gzip.compress(body)
                self.send_header("Content-Encoding", "gzip")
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
