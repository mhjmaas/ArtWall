"""Test helpers that have the Curator suggest entries for the lists in a language."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.curating import curated, saving
from support.curator_runs import artwork_id
from support.proposing import (
    LOOK_AT_SIGNAC,
    finished,
    proposing,
    start,
)
from support.scripted_model import Script

IN_ENGLISH = "The works that are painted with small dots, and not with the brush."
IN_DUTCH = "De werken die met kleine stippen zijn gemaakt, en niet met de kwast."


def proposed(name: str, about: str = "Werken met stippen.") -> dict[str, str]:
    return {"name": name, "what_belongs_here": about, "reason": "Uit de map Signac"}


def propose(client: TestClient, scripts: list[Script], *turns: Any) -> Script:
    """Have the Curator propose lists, once for each of these lists of styles."""
    script = Script([LOOK_AT_SIGNAC, *(proposing(styles=one) for one in turns)])
    scripts.append(script)
    start(client)
    finished(client)
    return script


def suggest(client: TestClient, scripts: list[Script], *tags: str) -> Script:
    """Curate a work, and suggest these tags for it."""
    script = Script([saving(new_tags=list(tags))])
    scripts.append(script)
    curated(client, artwork_id(client, "Die Welle.jpg"))
    return script


def dismiss(client: TestClient, name: str) -> None:
    client.delete(
        "/api/lists/suggestions/tags", params={"name": name}
    ).raise_for_status()
