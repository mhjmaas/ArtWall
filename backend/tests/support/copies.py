"""Identical files in the art root."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from support.client import rescan
from support.edit_requests import SUNSET, save


def copy_to(art_root: Path, original: str, *copies: str) -> None:
    """Put copies of a file at other paths in the art root."""
    content = (art_root / original).read_bytes()
    for copy in copies:
        path = art_root / copy
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def missing(client: TestClient) -> tuple[int, int]:
    """Return how many works are missing, and how many copies of other works, as open
    pages hear it."""
    status: dict[str, Any] = client.get("/api/scan/status").json()
    return status["missing"], status["missing_copies"]


def missing_from(work: dict[str, Any]) -> list[str]:
    """Return the paths that the details of a work list as missing."""
    return [one["relative_path"] for one in work["places"] if one["missing"]]


def hang_favorite(client: TestClient, art_root: Path, *copies: str) -> dict[str, Any]:
    """Hang copies of a picture, and make it a Favorite with a title and a tag that the
    user filled in."""
    copy_to(art_root, SUNSET, *copies)
    rescan(client)
    edited = save(client, {"title": "Mine", "tags": ["Boats"]})
    address = f"/api/art/{edited['id']}/favorite"
    liked: dict[str, Any] = client.put(address, json={"favorite": True}).json()
    return liked
