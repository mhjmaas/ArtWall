"""Saving a change of one artwork, in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from typing import NamedTuple

from artwall.artworks.origins import USER
from artwall.artworks.record import ArtworkRecord, without_path
from artwall.catalog.lists.artists import spell_as_source, spell_as_user
from artwall.catalog.lists.entries import switched_off
from artwall.catalog.lists.same_artist import settle_artist
from artwall.catalog.lists.spelling import in_shown_names
from artwall.catalog.lists.suggestions import suggest_for_work
from artwall.catalog.queries import find_row, read_artwork
from artwall.catalog.queue.entries import add, earlier_status, leave_queue, tidy
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.artists import with_known_artist
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import Curation, apply_curation
from artwall.catalog.saving.edit import (
    ArtworkEdit,
    add_to_lists,
    apply_edit,
    spelled_as_listed,
)
from artwall.catalog.snapshot import advance_snapshot
from artwall.core.codes import ToldCode


def set_favorite(
    connection: sqlite3.Connection, artwork_id: str, favorite: bool
) -> ArtworkRecord | None:
    """Make an artwork a Favorite or not, and return it, or None if unknown."""
    cursor = connection.execute(
        "UPDATE artworks SET favorite = ? WHERE id = ?",
        (favorite, without_path(artwork_id)),
    )
    if cursor.rowcount == 0:
        return None
    return read_artwork(connection, without_path(artwork_id))


def keep_curator_steps(
    connection: sqlite3.Connection, artwork_id: str, steps: Sequence[ToldCode]
) -> bool:
    """Keep what the Curator's latest task on an artwork did, and tell whether the
    artwork is there."""
    row = find_row(connection, artwork_id)
    if row is None:
        return False
    connection.execute(
        "UPDATE artworks SET curator_steps = ? WHERE id = ?",
        (json.dumps(list(steps)), row["id"]),
    )
    return True


class SavedEdit(NamedTuple):
    """An artwork as it is after a user changed it."""

    record: ArtworkRecord
    one_artist_now: tuple[str, ...] = ()
    """The names of the artists whom saving it made one."""


def save_edit(
    connection: sqlite3.Connection, artwork_id: str, edit: ArtworkEdit
) -> SavedEdit | None:
    """Save what a user changed as a new snapshot, and return what became of it, or None
    if the artwork is unknown."""
    row = find_row(connection, artwork_id)
    if row is None:
        return None
    record = detailed_record(connection, row, edit.language)
    record = apply_edit(record, spelled_as_listed(connection, record, edit))
    add_to_lists(connection, record)
    update_record(connection, record)
    if "artist" in edit.changes:
        origin = record.origins.fields.get("artist", USER)
        spell_as_user(
            connection, record.id, record.artist, origin, language=record.shown_in
        )
    one_now = settle_edited_artist(connection, record, edit)
    advance_snapshot(connection)
    tidy(connection, record.id)
    saved = read_artwork(connection, record.id)
    return saved and SavedEdit(saved, one_now)


def settle_edited_artist(
    connection: sqlite3.Connection, record: ArtworkRecord, edit: ArtworkEdit
) -> tuple[str, ...]:
    """Keep what a source tells about the artist whom a user took over from it, for a
    work that is stored. Return the names of the artists who became one by that."""
    if edit.artist is None or record.artist is None:
        return ()
    settled = settle_artist(
        connection, record.id, record.artist, edit.artist, chosen_by_user=True
    )
    return settled.one_now


def save_curation(
    connection: sqlite3.Connection,
    artwork_id: str,
    curation: Curation,
    choices: Choices,
    *,
    publish: bool,
) -> ArtworkRecord | None:
    """Save what the Curator found, as a new snapshot if asked to, and return the
    artwork, or None if unknown.

    What the artwork is now decides, so values that a user filled in while the Curator
    was busy stay. Raises NotArtError for what is no art (any more). The work leaves the
    Curator's queue in the same transaction, so that it is never curated twice.
    """
    row = find_row(connection, artwork_id)
    if row is None:
        return None
    earlier = earlier_status(connection, row["id"])
    before = detailed_record(connection, row)
    found = in_shown_names(connection, curation)
    record = apply_curation(
        before,
        with_known_artist(connection, found, before, choices),
        choices,
        earlier=earlier,
        switched_off=switched_off(connection),
    )
    update_record(connection, record)
    if record.artist != before.artist:
        origin = record.origins.fields["artist"]
        spell_as_source(connection, record.id, record.artist, origin)
    if curation.artist and record.artist and "details" in choices.parts:
        settled = settle_artist(connection, record.id, record.artist, curation.artist)
        record = replace(record, artist=settled.name)
    if publish:
        advance_snapshot(connection)
    leave_queue(connection, record.id)
    if row["id"] != artwork_id and record.curation_status == "unable-to-match":
        # The Curator saw the picture from before its file changed.
        add(connection, [record.id], "rest", None)
    for one in curation.suggestions:
        suggest_for_work(connection, one, record.id)
    return record
