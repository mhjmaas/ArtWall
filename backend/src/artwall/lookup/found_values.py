"""Telling which values of an edit were really found, whatever the browser says."""

from __future__ import annotations

from collections.abc import Mapping
from typing import get_args

from pydantic import BaseModel, ConfigDict

from artwall.artworks.origins import Origin, OriginField, Origins
from artwall.artworks.search_text import name_key
from artwall.catalog.edit import EditedFields
from artwall.lookup.recent_results import FoundResult, RecentResults


class FoundInput(BaseModel):
    """The references of the results that values were taken from."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    artist: str | None = None
    year: str | None = None
    style: str | None = None
    description: str | None = None
    tags: dict[str, str] = {}


class FoundValues:
    """Compares new values with the results that they are said to come from."""

    def __init__(self, found: FoundInput, recent: RecentResults) -> None:
        self._found = found
        self._recent = recent

    def result_for(self, field: OriginField) -> FoundResult | None:
        """Return the result that a field is said to come from, if there is one."""
        reference = getattr(self._found, field, None)
        return self._recent.get(reference) if reference else None

    def has(self, field: OriginField, value: object) -> bool:
        """Tell whether the source has this value, with names in any letter case."""
        found = self.result_for(field)
        if found is None or value is None:
            return False
        in_source = getattr(found.result, field)
        if field in ("year", "description"):
            return bool(value == in_source)
        return in_source is not None and _same_name(str(value), in_source)

    def origins(self, changes: EditedFields) -> Origins:
        """Return the origins of the values that are still as they were found."""
        fields: dict[OriginField, Origin] = {}
        for field in get_args(OriginField):
            found = self.result_for(field)
            if found and self.has(field, changes.get(field)):
                fields[field] = found.origin_of(field)
        return Origins(fields=fields, tags=self._tag_origins(changes.get("tags", ())))

    def _tag_origins(self, tags: tuple[str, ...]) -> Mapping[str, Origin]:
        origins = {}
        for tag, reference in self._found.tags.items():
            found = self._recent.get(reference)
            if (
                found
                and tag in tags
                and any(_same_name(tag, one) for one in found.result.tags)
            ):
                origins[tag] = found.origin
        return origins


def _same_name(name: str, other: str) -> bool:
    return name_key(name) == name_key(other)
