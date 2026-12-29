"""How the fake model translates what the Curator asks for: names, and the texts of a
work. A name gets an ending, and a sentence is Dutch of about the same length."""

from __future__ import annotations

import json
import re
from typing import Any

TOOLS = ("save_names", "save_names_and_texts", "save_translation")
"""The tools with which it saves them."""
_WORDS = [
    "de",
    "zee",
    "en",
    "het",
    "strand",
    "van",
    "de",
    "stad",
    "met",
    "een",
    "boot",
    "op",
    "het",
    "water",
    "in",
    "de",
    "zon",
]


def asks_for_translation(tools: list[str], text: str) -> bool:
    """Tell whether a request is one of those, and not Artwall's test of the model."""
    return bool(tools) and tools[0] in TOOLS and "as JSON:" in text


def translation(tool: str, text: str, ending: str) -> dict[str, Any]:
    """Return what it saves for a request."""
    found = re.search(r"as JSON:\n(.+)", text)
    assert found is not None
    told = json.loads(found[1])
    if tool == "save_translation":
        return _of_work(told, ending)
    return {"names_given": [_of_name(one, ending) for one in told]}


def _of_name(one: dict[str, Any], ending: str) -> dict[str, Any]:
    texts = {part: _dutch(one[part]) for part in ("sentence", "reason") if part in one}
    name = {"name": f"{one['name']}{ending}"} if "name" in one else {}
    return {"number": one["number"], **name, **texts}


def _of_work(told: dict[str, Any], ending: str) -> dict[str, Any]:
    texts = {
        part: _dutch(told[part]["text"])
        for part in ("description", "notes")
        if part in told
    }
    title = {"title": f"{told['title']['text']}{ending}"} if "title" in told else {}
    reasons = [
        {"number": one["number"], "text": _dutch(one["text"])}
        for one in told.get("reasons", ())
    ]
    return {**title, **texts, **({"reasons": reasons} if reasons else {})}


def _dutch(original: str) -> str:
    words: list[str] = []
    while len(" ".join(words)) < len(original) * 0.9:
        words.append(_WORDS[len(words) % len(_WORDS)])
    return f"{' '.join(words).capitalize()}."
