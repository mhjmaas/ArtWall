"""Where the stored values of an artwork came from."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

OriginType = Literal["file", "user", "source", "curator"]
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


FILE = Origin("file")
USER = Origin("user")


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
