"""What saving an edit changes about an artwork."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import TypedDict, get_args

from artwall.artworks.origins import USER, NameOrigins, OriginField, Origins
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.entries import add_entry, find_entry
from artwall.core.text import tidy_name

# The kind is not one of them, because it follows the folder until a user chose it.
_SINGLE_FIELDS: tuple[OriginField, ...] = tuple(
    name for name in get_args(OriginField) if name != "kind"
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
    """New values. A field that is left out stays as it is, and None clears it."""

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
        removed = {name_key(name): name for name in (*self.removed, *self.names)}
        return _Names(
            names=tuple(dict.fromkeys(new)),
            origins=merged,
            removed=tuple(name for key, name in removed.items() if key not in keys),
        )


def apply_edit(record: ArtworkRecord, edit: ArtworkEdit) -> ArtworkRecord:
    """Return the artwork as a user left it, which makes it checked by them."""
    return replace(
        with_changes(record, edit),
        curation_status="checked-by-you",
        match_not_confirmed=False,
    )


def with_changes(record: ArtworkRecord, edit: ArtworkEdit) -> ArtworkRecord:
    """Return the artwork with what a user changed, and the origins of that.

    A value that is the same as before keeps its origin, unless the edit has another one
    for it: it was found somewhere else then.
    """
    changes = edit.changes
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
    """Spell new tags and collections as the lists do."""
    changes = dict(edit.changes)
    for part, list_name, kept in (
        ("tags", "tag", record.tags),
        ("collections", "collection", record.collections),
    ):
        if part in changes:
            changes[part] = tuple(
                name if name in kept else _as_listed(connection, list_name, name)
                for name in changes[part]
            )
    return replace(edit, changes=EditedFields(**changes))


def _as_listed(connection: sqlite3.Connection, list_name: ListName, name: str) -> str:
    found = find_entry(connection, list_name, name)
    return name if found is None else found.name


def add_to_lists(connection: sqlite3.Connection, record: ArtworkRecord) -> None:
    """Give the style, tags, and collections of an artwork an entry in the lists.

    A user saved them, so those that are new are the user's.
    """
    if record.style:
        add_entry(connection, "style", record.style, by_user=True)
    for name in record.tags:
        add_entry(connection, "tag", name, by_user=True)
    for name in record.collections:
        add_entry(connection, "collection", name, by_user=True)
