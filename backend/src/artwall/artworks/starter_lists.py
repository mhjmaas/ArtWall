"""The styles and tags that Artwall starts with, from starter_lists.toml."""

from __future__ import annotations

import tomllib
from functools import cache
from importlib import resources
from typing import Literal

# What an entry of the lists is: an artwork has one style, and tags and collections.
ListName = Literal["style", "tag", "collection"]


@cache
def starter_entries() -> dict[ListName, dict[str, str]]:
    """Return the starter entries of each list, by name, with what belongs there."""
    text = (
        resources.files(__package__)
        .joinpath("starter_lists.toml")
        .read_text(encoding="utf-8")
    )
    data = tomllib.loads(text)
    return {
        "style": dict(data["styles"]),
        "tag": {
            name: description
            for group in data["tags"].values()
            for name, description in group.items()
        },
        "collection": {},
    }
