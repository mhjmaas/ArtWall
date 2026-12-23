"""A museum API on this computer, so that tests never call a real one."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

BEDROOM = {
    "id": 28560,
    "title": "The Bedroom",
    "artist_title": "Vincent van Gogh",
    "date_start": 1889,
    "style_title": "Post-Impressionism",
    "short_description": "<p>His room in <em>Arles</em> &amp; its bed.</p><p>One of 3.</p>",
    "term_titles": ["beds", "interiors", "Beds", "<i>oil</i>"],
    "image_id": "6644/829f",
}


@dataclass
class Answer:
    """What the museum sends back."""

    body: object = None
    status: int = 200
    headers: dict[str, str] = field(default_factory=dict)
    # Called with a function that sends bytes, in place of sending the body.
    stream: Callable[[Callable[[bytes], object]], None] | None = None


NOTHING: dict[str, Any] = {"data": []}
"""The body of an answer to a search that found nothing."""


def busy_for(seconds: int) -> Answer:
    """Return the answer of a museum that wants Artwall to wait."""
    return Answer({}, 429, {"Retry-After": str(seconds)})


@dataclass
class InTurns:
    """Answers one after the other, and then the last one again."""

    answers: list[Answer]


@dataclass
class ByWords:
    """Answers by the words of a search, for searches at the same time."""

    answers: dict[str, Answer]
    otherwise: Answer


@dataclass
class Museum:
    """Answers by path, and remembers what it was asked."""

    base: str
    answers: dict[str, InTurns | ByWords | Answer | object] = field(
        default_factory=dict
    )
    requests: list[dict[str, Any]] = field(default_factory=list)
    asked: threading.Condition = field(default_factory=threading.Condition)
    """Tells of each request, for a test that waits for one."""

    @property
    def paths(self) -> list[str]:
        """The paths that were asked for."""
        return [request["path"] for request in self.requests]

    def settings(self, **changes: object) -> dict[str, Any]:
        """Return the settings of a source that answers with complete results."""
        return {
            "name": "Museum",
            "search_address": f"{self.base}/search?q={{query}}",
            "results_path": "data",
            "details_address": "",
            # So many that no test waits for its turn to ask.
            "per_minute": 6_000,
            "fields": {
                "title": "title",
                "artist": "artist_title",
                "year": "date_start",
                "style": "style_title",
                "description": "short_description",
                "tags": "term_titles",
                "picture": "https://pictures.example/{image_id}/full.jpg",
                "link": "https://museum.example/works/{id}",
            },
            **changes,
        }


@contextmanager
def open_museum() -> Iterator[Museum]:
    """Run the museum. It has one work, and nothing at any other path."""
    museum = Museum("")
    museum.answers["/search"] = {"data": [BEDROOM]}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            address = urlsplit(self.path)
            museum.requests.append(
                {
                    "path": address.path,
                    "query": parse_qs(address.query),
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "at": time.monotonic(),
                }
            )
            found = museum.answers.get(address.path, Answer({}, 404))
            with museum.asked:
                museum.asked.notify_all()
            if isinstance(found, InTurns):
                turns = found.answers
                found = turns.pop(0) if len(turns) > 1 else turns[0]
            if isinstance(found, ByWords):
                [words] = parse_qs(address.query)["q"]
                found = found.answers.get(words, found.otherwise)
            answer = found if isinstance(found, Answer) else Answer(found)
            body = (
                answer.body
                if isinstance(answer.body, bytes)
                else json.dumps(answer.body).encode()
            )
            try:
                self.send_response(answer.status)
                for name, value in answer.headers.items():
                    self.send_header(name, value)
                self.end_headers()
                if answer.stream:
                    answer.stream(self.wfile.write)
                else:
                    self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # Artwall had enough.

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    museum.base = f"http://127.0.0.1:{server.server_port}"
    # shutdown() waits for serve_forever to look again, every half second by
    # default, which would add half a second to every test with a museum.
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    try:
        yield museum
    finally:
        server.shutdown()
        server.server_close()


def run_test(
    client: TestClient, museum: Museum, words: str = "the bedroom", **changes: object
) -> dict[str, Any]:
    """Test the settings of a source that is not saved."""
    settings = museum.settings(words=words, **changes)
    del settings["name"]
    response = client.post("/api/sources/test", json=settings)
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer
