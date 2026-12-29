"""Giving a work new values of the details that have no texts, and new names of tags and
collections."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from artwall.artworks.origins import CURATOR, Origin, OriginField, Origins
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.saving.what_stays import is_users

Value = str | int


def _added(
    names: tuple[str, ...],
    origins: Mapping[str, Origin],
    removed: tuple[str, ...],
    new: Mapping[str, Origin],
) -> tuple[tuple[str, ...], dict[str, Origin]]:
    """Add new names to tags or collections, but none that a user removed."""
    keys = {name_key(name) for name in (*names, *removed)}
    added = {name: origin for name, origin in new.items() if name_key(name) not in keys}
    return (*names, *added), {**origins, **added}


def with_new_values(
    record: ArtworkRecord,
    fields: Mapping[OriginField, tuple[Value, Origin]],
    tags: Mapping[str, Origin],
    collections: Mapping[str, Origin],
) -> ArtworkRecord:
    """Return the artwork with new values of the details that have no texts, and with
    the new names that a user did not remove."""
    values = {name: value for name, (value, _) in fields.items()}
    origins = record.origins
    new_tags, tag_origins = _added(record.tags, origins.tags, record.removed_tags, tags)
    new_collections, collection_origins = _added(
        record.collections,
        origins.collections,
        record.removed_collections,
        collections,
    )
    return replace(
        record,
        **values,
        tags=new_tags,
        collections=new_collections,
        origins=Origins(
            fields={
                **origins.fields,
                **{name: origin for name, (_, origin) in fields.items()},
            },
            tags=tag_origins,
            collections=collection_origins,
        ),
    )


def with_suggested(
    record: ArtworkRecord, list_name: ListName, name: str
) -> ArtworkRecord:
    """Return the artwork with an entry that the Curator suggested for it, once the
    user added it to the lists: a style where it has none, and a tag or collection
    unless the user removed it. The user's values stay, as always."""
    if list_name == "style":
        if record.style is not None or is_users(record, "style"):
            return record
        return with_new_values(record, {"style": (name, CURATOR)}, {}, {})
    new = {name: CURATOR}
    if list_name == "tag":
        return with_new_values(record, {}, new, {})
    return with_new_values(record, {}, {}, new)
