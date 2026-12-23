"""The user's own SearXNG on this computer. The same as the one of the backend's tests.
It answers as one did on 2026-12-23."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from support.local_server import Asked, Reply, serving


def image(picture: str, title: str, page: str) -> dict[str, Any]:
    """Return a picture as SearXNG has it, with the page that it is on."""
    return {"img_src": picture, "title": title, "url": page, "content": ""}


def general(address: str, title: str, snippet: str = "") -> dict[str, Any]:
    """Return a page as SearXNG has it."""
    return {"url": address, "title": title, "content": snippet}


@dataclass
class SearXNG:
    """Answers every search with the same, and remembers what it was asked."""

    base: str = ""
    general: list[dict[str, Any]] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    unresponsive: list[list[str]] = field(default_factory=list)
    gives_json: bool = True
    """Whether the user added it to the settings. It is not there at first."""
    reply: Reply | None = None
    """What it answers in place of anything else."""
    asked: list[dict[str, str]] = field(default_factory=list)

    @property
    def words(self) -> list[str]:
        """What was searched for, once for each kind."""
        return [one["q"] for one in self.asked]

    def answer(self, asked: Asked) -> Reply:
        """Answer a request as SearXNG does."""
        self.asked.append(asked.query)
        if self.reply is not None:
            return self.reply
        if asked.path != "/search":
            return Reply(404, b"<h1>Not found</h1>")
        if not self.gives_json:
            return Reply(403, b"<!doctype html><title>403 Forbidden</title>")
        assert asked.query["format"] == "json"
        kinds = {"general": self.general, "images": self.images}
        found = kinds[asked.query["categories"]]
        answer = {"results": found, "unresponsive_engines": self.unresponsive}
        return Reply(200, json.dumps(answer).encode())


@contextmanager
def open_searxng() -> Iterator[SearXNG]:
    """Run a SearXNG, which finds nothing yet."""
    searxng = SearXNG()
    with serving(searxng.answer) as searxng.base:
        yield searxng
