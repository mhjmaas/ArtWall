"""Test helpers that search the web as the Curator does, in the loop of an app."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

from artwall.lookup.web.found import Found
from artwall.lookup.web.search import WebSearch
from support.web_requests import web_search


@dataclass
class Counted:
    """An allowance without an end, which counts what was taken."""

    taken: int = 0

    def take(self, per_work: int) -> None:
        self.taken += 1

    def give_back(self) -> None:
        self.taken -= 1


def run(client: TestClient, asking: Callable[[], Awaitable[Any]]) -> Any:
    """Run something in Artwall's own loop, where its turns are."""
    assert client.portal is not None
    return client.portal.call(asking)


def search(
    client: TestClient, web: WebSearch, words: str, own: Counted | None = None
) -> Found:
    found: Found = run(client, lambda: web.search(words, own or Counted()))
    return found


def used(client: TestClient) -> int:
    count: int = web_search(client)["used_this_month"]
    return count
