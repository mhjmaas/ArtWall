"""Telling which values of an edit were really found, whatever the browser says."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict
from pydantic_core import PydanticCustomError

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import FILE, Origin, OriginField, Origins
from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.artworks.texts import Text, Texts, language_shown
from artwall.artworks.work_texts import texts_to_bring
from artwall.catalog.saving.edit import EditedFields
from artwall.catalog.saving.texts import TEXT_FIELDS, TextField
from artwall.core.form_input import tidy_text
from artwall.lookup.results.in_languages import (
    artist_told,
    descriptions_of,
    titles_of,
)
from artwall.lookup.results.recent import FoundResult, RecentResults

NameField = Literal["tags", "collections"]
ValueField = Literal["artist", "year", "style"]
"""What has one value for all languages. The others are texts or names."""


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


Spell = Callable[[ListName, Iterable[str]], Mapping[str, str]]
"""Returns the names that a list shows, by those that it knows them under in any
language. One that it does not have stays as it is."""

_LISTS: Mapping[NameField, ListName] = {"tags": "tag", "collections": "collection"}


@dataclass(frozen=True)
class _Values:
    """What a result or another work has, with where each value came from."""

    texts: Mapping[TextField, Texts]
    """What it brings, in every language."""
    values: Mapping[ValueField, object]
    """The others."""
    origin_of: Callable[[OriginField], Origin]
    names: Mapping[NameField, Mapping[str, Origin]]
    """Its tags and collections, as it calls them."""
    artist: ToldArtist | None = None
    """What a source tells about the artist."""

    @classmethod
    def by_result(cls, found: FoundResult) -> _Values:
        """Return what a source told."""
        result = found.result

        def with_origin(part: TextField, texts: Mapping[str, str]) -> Texts:
            origin = found.origin_of(part)
            return {language: Text(text, origin) for language, text in texts.items()}

        return cls(
            texts={
                "title": with_origin("title", titles_of(found)),
                "description": with_origin("description", descriptions_of(found)),
            },
            values={"year": result.year, "style": result.style},
            origin_of=found.origin_of,
            names={"tags": dict.fromkeys(result.tags, found.origin)},
            # The user says that it is this work.
            artist=artist_told(found, is_certain=True),
        )

    @classmethod
    def by_work(cls, work: ArtworkRecord) -> _Values:
        """Return what a work has now, as it shows in the language of the form. What its
        own file told has no stored origin."""

        def with_origins(
            names: Iterable[str], origins: Mapping[str, Origin]
        ) -> dict[str, Origin]:
            return {name: origins.get(name, FILE) for name in names}

        return cls(
            texts={part: texts_to_bring(work, part) for part in TEXT_FIELDS},
            values={"artist": work.artist, "year": work.year, "style": work.style},
            origin_of=lambda name: work.origins.fields.get(name, FILE),
            names={
                "tags": with_origins(work.tags, work.origins.tags),
                "collections": with_origins(work.collections, work.origins.collections),
            },
        )


class FoundValues:
    """Compares new values with the results and works that they are said to come
    from."""

    def __init__(
        self,
        found: FoundInput,
        recent: RecentResults,
        find_work: Callable[[str], ArtworkRecord | None],
        spell: Spell,
        language: str,
    ) -> None:
        """Take also what returns the work on the wall with an Artwork ID, as it shows
        in the language of the form, what spells names as the lists do, and that
        language."""
        self._found = found
        self._recent = recent
        self._find_work = find_work
        self._spell = spell
        self._language = language
        self._looked_up: dict[str, _Values | None] = {}

    def is_known(self, field: OriginField) -> bool:
        """Tell whether what a field is said to come from is still there."""
        return self._values_for(field) is not None

    def has(self, field: ValueField, value: object) -> bool:
        """Tell whether it has this value, with names in any letter case, and those of
        the lists and of artists also in another language."""
        told = self._values_for(field)
        if told is None or value is None:
            return False
        if field == "artist" and told.artist is not None:
            return name_key(str(value)) in map(name_key, told.artist.names.values())
        there = told.values.get(field)
        if there is None:
            return False
        if field == "style":
            return self._is_same("style", str(value), str(there))
        if field == "artist":
            return name_key(str(value)) == name_key(str(there))
        return bool(value == there)

    def origins(self, changes: EditedFields) -> Origins:
        """Return the origins of the values that are still as they were found. Texts
        have theirs with them."""
        fields: dict[OriginField, Origin] = {}
        for name in get_args(ValueField):
            told = self._values_for(name)
            if told and self.has(name, changes.get(name)):
                fields[name] = told.origin_of(name)
        return Origins(
            fields=fields,
            tags=self._origins_of("tags", changes.get("tags", ())),
            collections=self._origins_of("collections", changes.get("collections", ())),
        )

    def texts(self, changes: EditedFields) -> dict[TextField, Texts]:
        """Return the texts that are still as they were found, in every language in
        which they come along. The one that shows is spelled as the form has it."""
        found: dict[TextField, Texts] = {}
        for part in TEXT_FIELDS:
            told = self._values_for(part)
            value = changes.get(part)
            if told is None or not value:
                continue
            texts = told.texts[part]
            shown = language_shown(texts, self._language)
            if shown is not None and _are_same(part, value, texts[shown].text):
                found[part] = {**texts, shown: replace(texts[shown], text=value)}
        return found

    def artist(self, changes: EditedFields) -> ToldArtist | None:
        """Return what a source tells about the artist whom it gave, if one did."""
        told = self._values_for("artist")
        has_it = told is not None and self.has("artist", changes.get("artist"))
        return told.artist if told and has_it else None

    def _origins_of(self, field: NameField, names: Iterable[str]) -> dict[str, Origin]:
        origins = {}
        references: Mapping[str, str] = getattr(self._found, field)
        for name in names:
            told = self._values_of(references[name]) if name in references else None
            for there, origin in told.names.get(field, {}).items() if told else ():
                if self._is_same(_LISTS[field], name, there):
                    origins[name] = origin
        return origins

    def _is_same(self, list_name: ListName, name: str, there: str) -> bool:
        """Tell whether two names stand for one entry of a list. The page shows what a
        source found as the list calls it."""
        if name_key(name) == name_key(there):
            return True
        shown = self._spell(list_name, (name, there))
        return name_key(shown[name]) == name_key(shown[there])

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


def _are_same(part: TextField, sent: str, there: str) -> bool:
    """Tell whether a text is the one that was found, which a form can have tidied."""
    if part == "title":
        return name_key(sent) == name_key(there)
    return sent == _as_sent(there)


def _as_sent(description: str) -> str | None:
    """Return a description as it is once a form has sent it, because one from a file
    may have other spaces."""
    try:
        return tidy_text(description, line_breaks=True)
    except PydanticCustomError:
        return None  # No form can send that.
