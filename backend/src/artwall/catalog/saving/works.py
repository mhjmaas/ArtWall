"""Saving a change of one artwork, in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from typing import NamedTuple

from artwall.artworks.origins import USER
from artwall.artworks.record import ArtworkRecord, without_path
from artwall.catalog.lists.artists.entries import spell_as_source, spell_as_user
from artwall.catalog.lists.artists.one_artist import (
    keep_name_by_curator,
    settle_artist,
)
from artwall.catalog.lists.artists.same_artist import (
    SameArtistChangedError,
    say_same_artist,
)
from artwall.catalog.lists.entries import switched_off
from artwall.catalog.lists.proposing.suggestions import suggest_for_work
from artwall.catalog.lists.spelling import in_shown_names
from artwall.catalog.queries import find_row, read_artwork
from artwall.catalog.queue.entries import add, earlier_status, leave_queue, tidy
from artwall.catalog.records import detailed_record, update_record
from artwall.catalog.saving.another_match import is_another_match, languages_made
from artwall.catalog.saving.artists import with_known_artist
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import (
    Curation,
    apply_curation,
    fields_to_save,
)
from artwall.catalog.saving.edit import (
    ArtworkEdit,
    add_to_lists,
    apply_edit,
    spelled_as_listed,
    taken_over,
)
from artwall.catalog.saving.texts import with_match_by_hand
from artwall.catalog.snapshot import advance_snapshot
from artwall.catalog.texts.works import hold_nothing_back
from artwall.catalog.translating.asked import note_asked
from artwall.catalog.translating.by_itself import wait_by_itself
from artwall.core.codes import ToldCode
from artwall.languages.offered import OFFERED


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
    if the artwork is unknown. Raises SameArtistChangedError."""
    row = find_row(connection, artwork_id)
    if row is None:
        return None
    before = detailed_record(connection, row, edit.language)
    record = apply_edit(before, spelled_as_listed(connection, before, edit))
    is_another = row["curation_status"] != "not-curated" and is_another_match(
        before, taken_over(edit)
    )
    if is_another:
        record = with_match_by_hand(before, record)
    record, said_one = with_same_artist(connection, record, edit)
    add_to_lists(connection, record)
    update_record(connection, record)
    settled = keep_edited_artist(connection, record, edit)
    if is_another:
        others = languages_made(before) - {record.shown_in}
        wait_by_itself(connection, row["number"], others)
    if "kind" in edit.changes:
        hold_nothing_back(connection)
    advance_snapshot(connection)
    tidy(connection, record.id)
    saved = read_artwork(connection, record.id)
    return saved and SavedEdit(saved, said_one or settled)


def with_same_artist(
    connection: sqlite3.Connection, record: ArtworkRecord, edit: ArtworkEdit
) -> tuple[ArtworkRecord, tuple[str, ...]]:
    """Do what a user said yes to about the artist of an edited work, which is not
    stored yet. Return the work with the name that this artist shows now, and the names
    of two who became one. Raises SameArtistChangedError."""
    if edit.same_artist is None:
        return record, ()
    typed = edit.changes.get("artist")
    if typed is None:
        raise SameArtistChangedError
    now = say_same_artist(
        connection, record.id, typed, edit.same_artist, record.shown_in
    )
    return replace(record, artist=now.name), now.one_now


def keep_edited_artist(
    connection: sqlite3.Connection, record: ArtworkRecord, edit: ArtworkEdit
) -> tuple[str, ...]:
    """Spell the artist of a work that is stored as the user did, and keep what a source
    tells about an artist whom they took over from it. Return the names of the artists
    who became one by that."""
    typed = edit.changes.get("artist")
    if typed is None:
        return ()
    origin = record.origins.fields.get("artist", USER)
    spell_as_user(connection, record.id, typed, origin, language=record.shown_in)
    if edit.artist is None:
        return ()
    settled = settle_artist(
        connection, record.id, typed, edit.artist, chosen_by_user=True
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
    earlier = earlier_status(connection, row["id"]) or row["curation_status"]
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
    if record.artist and "details" in choices.parts:
        name = _with_names_found(connection, record.id, record.artist, curation)
        record = replace(record, artist=name)
    note_asked(connection, row["number"], curation.pages_read, OFFERED)
    if publish:
        advance_snapshot(connection)
    leave_queue(connection, record.id)
    fields = fields_to_save(before, curation, choices)
    if earlier != "not-curated" and is_another_match(
        before, fields, curation.pages_read
    ):
        others = languages_made(before) - {curation.language}
        wait_by_itself(connection, row["number"], others)
    if row["id"] != artwork_id and record.curation_status == "unable-to-match":
        # The Curator saw the picture from before its file changed.
        add(connection, [record.id], "rest", None)
    for one in curation.suggestions:
        suggest_for_work(connection, one, record.id, curation.language)
    return record


def _with_names_found(
    connection: sqlite3.Connection, artwork_id: str, name: str, curation: Curation
) -> str:
    """Keep what the sources and the Curator call the artist of a work, and return the
    name that shows."""
    of_match = (curation.artist,) if curation.artist else ()
    for told in (*of_match, *curation.settled.artists):
        name = settle_artist(connection, artwork_id, name, told).name
    if curation.settled.artist_name:
        name = keep_name_by_curator(
            connection, artwork_id, curation.settled.artist_name, curation.language
        )
    return name
