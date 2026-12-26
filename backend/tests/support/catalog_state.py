"""All that the API tells about the catalog, to compare one with another."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def everything(client: TestClient) -> dict[str, Any]:
    """Return all that the API tells about the catalog, but not when it changed."""
    wall = client.get("/api/art", params={"limit": 100}).json()
    sections = client.get("/api/art/sections").json()
    status = client.get("/api/scan/status").json()
    options = client.get("/api/art/options").json()
    options.pop("snapshot")
    return {
        "works": [client.get(f"/api/art/{one['id']}").json() for one in wall["items"]],
        "total": wall["total"],
        "sections": sections["sections"],
        "options": options,
        "folders": client.get("/api/folders").json(),
        "lists": client.get("/api/lists").json(),
        "names": client.get("/api/file-names").json(),
        "found": [
            [
                one["id"]
                for one in client.get("/api/art", params={"q": q}).json()["items"]
            ]
            for q in ("harbor", "albums", "monet")
        ],
        "counts": [status[name] for name in ("count", "missing", "missing_copies")],
    }
