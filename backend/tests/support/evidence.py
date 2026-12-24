"""What Artwall gathered about a work for a scripted model, before its first turn."""

from __future__ import annotations

import json
from itertools import pairwise
from typing import Any

from fastapi.testclient import TestClient
from pydantic_ai.messages import BinaryContent, UserPromptPart

from artwall.curator.curating.gathering import ABOUT
from support.curating import curated, edit, saving
from support.scripted_model import Script, Turn


def _asked(script: Script) -> list[Any]:
    """Return the parts of the first request, without the instructions."""
    [prompt] = [
        part
        for message in script.first_request()
        for part in message.parts
        if isinstance(part, UserPromptPart)
    ]
    content = prompt.content
    return [content] if isinstance(content, str) else list(content)


def request_of(script: Script) -> str:
    """Return what the model was asked, without the evidence."""
    return str(_asked(script)[0]).partition(f"\n\n{ABOUT}\n")[0]


def evidence_of(script: Script) -> dict[str, Any]:
    """Return what Artwall found out, as the model got it."""
    found: dict[str, Any] = json.loads(str(_asked(script)[0]).partition(ABOUT)[2])
    return found


def shown_with(script: Script) -> list[str]:
    """Return what the pictures in the first request are of."""
    parts = _asked(script)
    return [
        str(before).removesuffix(":")
        for before, part in pairwise(parts)
        if isinstance(part, BinaryContent)
    ]


def tell_nothing(client: TestClient, artwork: str) -> None:
    """Take the title of a work away, so that Artwall has nothing to search the sources
    for by itself, and the Curator has to."""
    edit(client, artwork, {"title": "Untitled", "artist": ""})


def curate(
    client: TestClient, scripts: list[Script], work: str, *turns: Turn
) -> Script:
    """Curate a work with these turns, or give it up at once."""
    script = Script(list(turns) or [saving(), saving()])
    scripts.append(script)
    curated(client, work)
    return script
