"""Where the stored values of an artwork came from."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Literal

# "artwall" is only for the names and sentences of the starter lists, and never for what
# an artwork has.
OriginType = Literal["file", "user", "source", "curator", "artwall"]
OriginField = Literal["title", "artist", "year", "style", "kind", "description"]
NameOrigins = Mapping[str, "Origin"]


@dataclass(frozen=True)
class Origin:
    """Who provided a value. A source has a name and a link, and so has the Curator
    for a value that it rewrote from a source's."""

    type: OriginType
    name: str | None = None
    link: str | None = None

    def as_dict(self) -> dict[str, str]:
        """Return the origin as JSON, without what it does not have."""
        values = {"type": self.type, "name": self.name, "link": self.link}
        return {key: value for key, value in values.items() if value is not None}


def is_a_source(origin: Origin) -> bool:
    """Tell whether a value came from a source, also through the Curator."""
    return origin.type == "source" or (origin.type == "curator" and bool(origin.name))


FILE = Origin("file")
USER = Origin("user")
CURATOR = Origin("curator")
ARTWALL = Origin("artwall")


# Few origins stand in very many places.
@lru_cache(maxsize=10_000)
def origin_text(origin: Origin) -> str:
    """Return an origin as the catalog keeps it."""
    return json.dumps(origin.as_dict())


@lru_cache(maxsize=10_000)
def origin_from(text: str) -> Origin:
    """Return an origin that the catalog kept."""
    try:
        return Origin(**json.loads(text))
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid origin in catalog") from error


@dataclass(frozen=True)
class Origins:
    """The origins of an artwork's values, except for those that are from the file.

    Most values are, so leaving them out keeps the catalog small and scans fast. A
    field that is empty but has an origin was cleared on purpose.
    """

    fields: Mapping[OriginField, Origin] = field(default_factory=dict)
    # By the names as the artwork has them.
    tags: NameOrigins = field(default_factory=dict)
    collections: NameOrigins = field(default_factory=dict)
