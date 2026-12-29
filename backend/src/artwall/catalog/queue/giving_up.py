"""Counting the tries of a work, and giving up on it after the last one, in SQL that runs
in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3

from artwall.catalog.queue.entries import current_id
from artwall.catalog.saving.curation import without_a_match
from artwall.core.codes import ToldCode, codes_in

MOST_TRIES = 3


def fail(connection: sqlite3.Connection, artwork_id: str, reason: ToldCode) -> bool:
    """Count a failed try. After the last one, the work leaves the queue as Unable to
    match, or with the match that it had. Its notes stay, with the reason below them in
    place of that of an earlier time. Return whether it left."""
    artwork_id = current_id(connection, artwork_id)
    cursor = connection.execute(
        "UPDATE curator_queue SET busy = 0, tries = tries + 1 WHERE artwork_id = ?"
        " RETURNING tries, earlier",
        (artwork_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    if row is None or row["tries"] < MOST_TRIES:
        return False
    status = without_a_match(row["earlier"])
    connection.execute("DELETE FROM curator_queue WHERE artwork_id = ?", (artwork_id,))
    stored = connection.execute(
        "SELECT artwalls_notes FROM artworks WHERE id = ?", (artwork_id,)
    ).fetchone()
    if stored is not None:
        earlier = codes_in("curator-gave-up")
        kept = [one for one in json.loads(stored[0]) if one["code"] not in earlier]
        connection.execute(
            "UPDATE artworks SET curation_status = ?, artwalls_notes = ?"
            " WHERE id = ? AND curation_status = 'waiting'",
            (status, json.dumps([*kept, reason]), artwork_id),
        )
    return True
