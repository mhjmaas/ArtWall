"""Trying the Curator out with scripted models."""

from __future__ import annotations

from functools import partial

from fastapi.testclient import TestClient

from artwall.curator.curating.trying import WAYS, try_curating


def try_in(client: TestClient, chosen: str | None = "nl", works: int = 1) -> str:
    """Try the Curator out in a language, and return the report."""
    curator = client.app.state.curator  # type: ignore[attr-defined]
    portal = client.portal  # type: ignore[attr-defined]
    way = [WAYS["step-by-step"]]
    trial = partial(try_curating, curator, works=works, ways=way, language=chosen)
    page: str = portal.call(trial).read_text(encoding="utf-8")
    return page
