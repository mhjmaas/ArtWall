"""Tavily on this computer, so that browser tests never call it. The same as the one of
the backend's tests. It answers as Tavily did on 2026-12-23."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from support.local_server import Asked, Reply, serving

KEY = "tvly-secret+key/1"


def tavily_page(
    address: str,
    title: str,
    text: str | None = "",
    *pictures: tuple[str, str],
    snippet: str = "",
) -> dict[str, Any]:
    """Return a page as Tavily has it, with its pictures and what it says of them."""
    return {
        "url": address,
        "title": title,
        "content": snippet or (text or "")[:200],
        "raw_content": text,
        "score": 0.9,
        "images": [{"url": one, "description": told} for one, told in pictures],
    }


@dataclass
class Tavily:
    """Answers every search with its pages, and remembers what it was asked."""

    base: str = ""
    pages: list[dict[str, Any]] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    """Pictures of which it does not tell the page."""
    searches: list[dict[str, Any]] = field(default_factory=list)
    checks: int = 0
    status: int | None = None
    """What it answers in place of anything else."""
    retry_after: int | None = None
    refuses: bool = False
    """Does not accept the key any more."""
    repeats_key: bool = False
    slow: float = 0

    @property
    def words(self) -> list[str]:
        """What was searched for."""
        return [one["query"] for one in self.searches]

    def answer(self, asked: Asked) -> Reply:
        """Answer a request as Tavily does."""
        if asked.path == "/search":
            self.searches.append(json.loads(asked.body))
        else:
            assert (asked.method, asked.path) == ("GET", "/usage")
            self.checks += 1
        time.sleep(self.slow)
        given = asked.headers.get("authorization", "")
        if self.refuses or given != f"Bearer {KEY}":
            return _json(401, {"detail": {"error": f"Unauthorized: {given}"}})
        if self.status is not None:
            headers = (
                (("Retry-After", str(self.retry_after)),) if self.retry_after else ()
            )
            return _json(self.status, {"detail": {"error": given}}, headers)
        if asked.path == "/usage":
            return _json(200, {"key": {"usage": 0, "limit": 1_000}})
        answer: dict[str, Any] = {"results": self.pages, "images": self.images}
        if self.repeats_key:
            answer = {
                **answer,
                "query": given,
                "results": [
                    {**one, "content": f"Asked with {KEY}"} for one in self.pages
                ],
            }
        return _json(200, answer)


def _json(
    status: int, answer: object, headers: tuple[tuple[str, str], ...] = ()
) -> Reply:
    return Reply(status, json.dumps(answer).encode(), headers)


@contextmanager
def open_tavily() -> Iterator[Tavily]:
    """Run Tavily, which finds nothing yet."""
    tavily = Tavily()
    with serving(tavily.answer) as tavily.base:
        yield tavily
