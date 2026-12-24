"""Test helpers that give Artwall the keys of WikiArt, and look artworks up in it."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.fake_wikiart import ACCESS, SECRET
from support.lookup_requests import look_up

CODES = "/api/sources/wikiart/codes"


def give_keys(
    client: TestClient, access: str = ACCESS, secret: str = SECRET
) -> dict[str, Any]:
    """Enter two keys, and return what came of checking them."""
    response = client.put(CODES, json={"access_code": access, "secret_code": secret})
    assert response.status_code == 200, response.text
    answer: dict[str, Any] = response.json()
    return answer


def ask_wikiart(client: TestClient, words: str) -> list[dict[str, Any]]:
    """Search WikiArt, and return its results."""
    return look_up(client, "wikiart", words)


def allow(client: TestClient, per_hour: object) -> None:
    """Set how often WikiArt can be asked in an hour. Checking the keys takes one."""
    limits = {"per_minute": 6_000, "at_once": 1, "per_hour": per_hour}
    response = client.put("/api/sources/wikiart", json=limits)
    assert response.status_code == 200, response.text
