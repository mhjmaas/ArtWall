"""Telling which values of an edit were really found, whatever the browser says."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import get_args

from pydantic import BaseModel, ConfigDict
from pydantic_core import PydanticCustomError

from artwall.artworks.origins import FILE, Origin, OriginField, Origins
from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.artworks.search_text import name_key
from artwall.artworks.told_artist import ToldArtist
from artwall.artworks.work_texts import shown_of, texts_of
from artwall.catalog.saving.edit import EditedFields
from artwall.catalog.saving.texts import TEXT_FIELDS, TextField
from artwall.core.form_input import tidy_text
from artwall.lookup.results.in_languages import (
    artist_told,
    description_language,
    title_language,
)
from artwall.lookup.results.recent import FoundResult, RecentResults


class FoundInput(BaseModel):
    """Where values were taken from: the reference of a result, or the Artwork ID of
    another work."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    artist: str | None = None
    year: str | None = None
    style: str | None = None
    description: str | None = None
    tags: dict[str, str] = {}
    collections: dict[str, str] = {}


@dataclass(frozen=True)
class _Values:
    """What a result or another work has, with where each value came from."""

    values: Mapping[OriginField, object]
    origin_of: Callable[[OriginField], Origin]
    tags: Mapping[str, Origin]
    """By the key of the name."""
    collections: Mapping[str, Origin] = field(default_factory=dict)
    languages: Mapping[TextField, str] = field(default_factory=dict)
    """Of the texts, where it is known by more than the origin."""
    artist: ToldArtist | None = None
    """What a source tells about the artist."""

    @classmethod
    def by_result(cls, found: FoundResult) -> _Values:
        """Return what a source told."""
        result = found.result
        return cls(
            values={
                "title": result.title,
                "artist": result.artist,
                "year": result.year,
                "style": result.style,
                "description": result.description,
            },
            origin_of=found.origin_of,
            tags={name_key(tag): found.origin for tag in result.tags},
            languages={
                "title": title_language(found),
                "description": description_language(found),
            },
            # The user says that it is this work.
            artist=artist_told(found, is_certain=True),
        )

    @classmethod
    def by_work(cls, work: ArtworkRecord) -> _Values:
        """Return what a work has now. What its own file told has no stored origin."""

        def with_origins(
            names: Iterable[str], origins: Mapping[str, Origin]
        ) -> dict[str, Origin]:
            return {name_key(name): origins.get(name, FILE) for name in names}

        shown = {
            part: shown_of(part, texts_of(work, part), work.shown_in)
            for part in TEXT_FIELDS
        }
        return cls(
            values={
                "title": work.title,
                "artist": work.artist,
                "year": work.year,
                "style": work.style,
                "description": _as_sent(work.description),
            },
            origin_of=lambda name: work.origins.fields.get(name, FILE),
            tags=with_origins(work.tags, work.origins.tags),
            collections=with_origins(work.collections, work.origins.collections),
            languages={part: one.language for part, one in shown.items() if one},
        )


class FoundValues:
    """Compares new values with the results and works that they are said to come
    from."""

    def __init__(
        self,
        found: FoundInput,
        recent: RecentResults,
        find_work: Callable[[str], ArtworkRecord | None],
    ) -> None:
        """Take also what returns the work on the wall with an Artwork ID."""
        self._found = found
        self._recent = recent
        self._find_work = find_work
        self._looked_up: dict[str, _Values | None] = {}

    def is_known(self, field: OriginField) -> bool:
        """Tell whether what a field is said to come from is still there."""
        return self._values_for(field) is not None

    def has(self, field: OriginField, value: object) -> bool:
        """Tell whether it has this value, with names in any letter case."""
        told = self._values_for(field)
        if told is None or value is None:
            return False
        there = told.values.get(field)
        if field in ("year", "description"):
            return bool(value == there)
        return there is not None and name_key(str(value)) == name_key(str(there))

    def origins(self, changes: EditedFields) -> Origins:
        """Return the origins of the values that are still as they were found."""
        fields: dict[OriginField, Origin] = {}
        for name in get_args(OriginField):
            told = self._values_for(name)
            if told and self.has(name, changes.get(name)):
                fields[name] = told.origin_of(name)
        return Origins(
            fields=fields,
            tags=self._origins_of(
                changes.get("tags", ()), self._found.tags, lambda told: told.tags
            ),
            collections=self._origins_of(
                changes.get("collections", ()),
                self._found.collections,
                lambda told: told.collections,
            ),
        )

    def languages(self, changes: EditedFields) -> dict[TextField, str]:
        """Return the languages of the texts that are still as they were found, where
        they are known."""
        languages: dict[TextField, str] = {}
        for part in TEXT_FIELDS:
            told = self._values_for(part)
            if told and part in told.languages and self.has(part, changes.get(part)):
                languages[part] = told.languages[part]
        return languages

    def artist(self, changes: EditedFields) -> ToldArtist | None:
        """Return what a source tells about the artist whom it gave, if one did."""
        told = self._values_for("artist")
        has_it = told is not None and self.has("artist", changes.get("artist"))
        return told.artist if told and has_it else None

    def _origins_of(
        self,
        names: tuple[str, ...],
        references: Mapping[str, str],
        there: Callable[[_Values], Mapping[str, Origin]],
    ) -> Mapping[str, Origin]:
        origins = {}
        for name, reference in references.items():
            told = self._values_of(reference)
            origin = there(told).get(name_key(name)) if told else None
            if origin and name in names:
                origins[name] = origin
        return origins

    def _values_for(self, field: OriginField) -> _Values | None:
        reference = getattr(self._found, field, None)
        return self._values_of(reference) if reference else None

    def _values_of(self, reference: str) -> _Values | None:
        if reference not in self._looked_up:
            self._looked_up[reference] = self._look_up(reference)
        return self._looked_up[reference]

    def _look_up(self, reference: str) -> _Values | None:
        # A reference of a result never has a colon.
        if reference.startswith(make_artwork_id("")):
            work = self._find_work(reference)
            return work and _Values.by_work(work)
        found = self._recent.get(reference)
        return found and _Values.by_result(found)


def _as_sent(description: str | None) -> str | None:
    """Return the description of a work as it is once a form has sent it, because one
    from a file may have other spaces."""
    if description is None:
        return None
    try:
        return tidy_text(description, line_breaks=True)
    except PydanticCustomError:
        return None  # No form can send that.
