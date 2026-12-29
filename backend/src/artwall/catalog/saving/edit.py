"""What saving an edit changes about an artwork."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TypedDict, get_args

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import (
    FILE,
    USER,
    NameOrigins,
    Origin,
    OriginField,
    Origins,
    is_a_source,
)
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.artworks.texts import Texts
from artwall.catalog.lists.artists.same_artist import SameArtist
from artwall.catalog.lists.entries import add_entry
from artwall.catalog.lists.spelling import by_shown_name, shown_names
from artwall.catalog.saving.texts import TEXT_FIELDS, TextField, edited, with_found
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN

# The kind is not one of them, because it follows the folder until a user chose it, and
# neither are those with a text for each language.
_SINGLE_FIELDS: tuple[OriginField, ...] = tuple(
    name for name in get_args(OriginField) if name not in ("kind", *TEXT_FIELDS)
)

FIRST_YEAR, LAST_YEAR = 1, 2100
# In characters. The frontend has the same limits, in editRules.ts.
MAX_LENGTHS = {
    "title": 500,
    "artist": 200,
    "style": 100,
    "description": 10_000,
    "tags": 100,
    "collections": 100,
}


class EditedFields(TypedDict, total=False):
    """New values. A field that is left out stays as it is, and None clears it, or an
    empty title."""

    title: str
    artist: str | None
    year: int | None
    style: str | None
    # None lets it follow its folder again.
    kind: ArtworkKind | None
    description: str | None
    tags: tuple[str, ...]
    collections: tuple[str, ...]


@dataclass(frozen=True)
class ArtworkEdit:
    """Validated changes by a user, and the origins of those that they looked up."""

    changes: EditedFields
    origins: Origins = field(default_factory=Origins)
    language: str | None = None
    """That of the form. Without one, it is the language of the catalog."""
    texts: Mapping[TextField, Texts] = field(default_factory=dict)
    """Those among the changes that they looked up, in every language in which they come
    along."""
    artist: ToldArtist | None = None
    """What the source tells about an artist whom they looked up."""
    same_artist: SameArtist | None = None
    """What they said yes to: that the new name is one of the same artist, for all of
    the artist's works. Without it, another name changes this artwork only."""


@dataclass(frozen=True)
class _Names:
    """The tags or the collections of an artwork."""

    names: tuple[str, ...]
    origins: NameOrigins
    removed: tuple[str, ...]

    def changed_to(self, names: Sequence[str], origins: NameOrigins) -> _Names:
        """Keep the origins of names that stay, and remember those that go.

        A stored name stays exactly as it is, because other artworks share it. A new
        one that only differs from another in letter case or spaces is left out.
        """
        kept = [name for name in names if name in self.names]
        keys = {name_key(name) for name in kept}
        new_origins = {name_key(name): origin for name, origin in origins.items()}
        new: list[str] = []
        merged = {name: self.origins[name] for name in kept if name in self.origins}
        for name in names:
            key = name_key(name)
            if name in self.names:
                new.append(name)
            elif key not in keys:
                keys.add(key)
                new.append(tidy_name(name))
                merged[tidy_name(name)] = new_origins.get(key, USER)
        # By their very spelling, because two entries can differ in letter case alone.
        gone = dict.fromkeys(
            name for name in (*self.removed, *self.names) if name not in new
        )
        return _Names(
            names=tuple(dict.fromkeys(new)),
            origins=merged,
            removed=tuple(gone),
        )


def apply_edit(record: ArtworkRecord, edit: ArtworkEdit) -> ArtworkRecord:
    """Return the artwork as a user left it, which makes it checked by them."""
    return replace(
        with_changes(record, edit),
        curation_status="checked-by-you",
        match_not_confirmed=False,
    )


def taken_over(edit: ArtworkEdit) -> dict[OriginField, tuple[str | int, Origin]]:
    """Return the values that a user took over from sources, each with where it is
    from."""
    found: dict[OriginField, tuple[str | int, Origin]] = {
        part: (one.text, one.origin)
        for part, texts in edit.texts.items()
        for one in texts.values()
        if is_a_source(one.origin)
    }
    artist, origin = edit.changes.get("artist"), edit.origins.fields.get("artist")
    if artist and origin and is_a_source(origin):
        found["artist"] = (artist, origin)
    return found


def with_changes(record: ArtworkRecord, edit: ArtworkEdit) -> ArtworkRecord:
    """Return the artwork with what a user changed, and the origins of that.

    A value that is the same as before keeps its origin, unless the edit has another one
    for it: it was found somewhere else then. The texts of the artwork have to show in
    the language of the edit, which is where new ones are saved.
    """
    changes = edit.changes
    for part in TEXT_FIELDS:
        if part in edit.texts:
            record = with_found(record, part, edit.texts[part])
        elif part in changes:
            record = edited(record, part, changes[part])
    values = {
        name: changes[name]
        for name in _SINGLE_FIELDS
        if name in changes and changes[name] != getattr(record, name)
    }
    tags = _Names(record.tags, record.origins.tags, record.removed_tags)
    if "tags" in changes and changes["tags"] != record.tags:
        tags = tags.changed_to(changes["tags"], edit.origins.tags)
    collections = _Names(
        record.collections, record.origins.collections, record.removed_collections
    )
    if "collections" in changes and changes["collections"] != record.collections:
        collections = collections.changed_to(
            changes["collections"], edit.origins.collections
        )
    fields = {
        **record.origins.fields,
        **{name: USER for name in values},
        **{
            name: edit.origins.fields[name]
            for name in _SINGLE_FIELDS
            if name in changes and name in edit.origins.fields
        },
    }
    own_kind = record.kind if "kind" in fields else None
    kind = changes.get("kind", own_kind)
    if kind != own_kind:
        fields.pop("kind", None)
        if kind is not None:
            fields["kind"] = edit.origins.fields.get("kind", USER)
    return replace(
        record,
        **values,
        kind=kind or record.folder_kind,
        tags=tags.names,
        removed_tags=tags.removed,
        collections=collections.names,
        removed_collections=collections.removed,
        origins=Origins(
            fields=fields,
            tags=tags.origins,
            collections=collections.origins,
        ),
    )


def spelled_as_listed(
    connection: sqlite3.Connection, record: ArtworkRecord, edit: ArtworkEdit
) -> ArtworkEdit:
    """Give new tags and collections the names that their entries show, whichever name
    in any language was typed."""
    changes, origins = edit.changes, edit.origins
    if "tags" in changes:
        tags = shown_names(connection, "tag", changes["tags"], record.tags)
        changes = {**changes, "tags": tuple(tags.values())}
        origins = replace(origins, tags=by_shown_name(origins.tags, tags))
    if "collections" in changes:
        names = shown_names(
            connection, "collection", changes["collections"], record.collections
        )
        changes = {**changes, "collections": tuple(names.values())}
        origins = replace(
            origins, collections=by_shown_name(origins.collections, names)
        )
    return replace(edit, changes=changes, origins=origins)


def add_to_lists(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    """Give the style, tags, and collections of an artwork an entry in the lists.

    A user saved them, so those that are new are the user's. Only a name that the user
    typed is in the language of the form, in which the texts of the artwork show.
    """
    origins = record.origins
    new: list[tuple[ListName, str, Origin]] = [
        *(("tag", name, origins.tags.get(name, FILE)) for name in record.tags),
        *(
            ("collection", name, origins.collections.get(name, FILE))
            for name in record.collections
        ),
    ]
    if record.style:
        new.append(("style", record.style, origins.fields.get("style", FILE)))
    for list_name, name, origin in new:
        add_entry(
            connection,
            list_name,
            name,
            language=record.shown_in if origin == USER else NOT_KNOWN,
            origin=origin,
            by_user=True,
        )
