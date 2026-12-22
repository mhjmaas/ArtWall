"""Test helpers for a title with an ending that the sources lack."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

from support.asking_again import SNOW
from support.fake_source import NOTHING, Answer, Museum

IBIS = "Scarlet Ibis"
ENDING = "from Birds of America"
FULL = f"{IBIS} {ENDING}"
EMPTY = Answer(NOTHING)
WORK = {**SNOW, "title": IBIS, "artist_title": "Robert Havell"}


def asked(museum: Museum) -> list[str]:
    """Return the words of the searches in the museum."""
    return [one["query"]["q"][0] for one in museum.requests if one["path"] == "/search"]


def slowly(seconds: float, body: dict[str, Any]) -> Answer:
    """Return an answer that comes after some seconds."""

    def stream(send: Callable[[bytes], object]) -> None:
        time.sleep(seconds)
        send(json.dumps(body).encode())

    return Answer(stream=stream)
