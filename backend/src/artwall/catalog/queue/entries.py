"""The works in the Curator's queue, in SQL that runs in the caller's transaction."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from artwall.artworks.record import CurationStatus
from artwall.catalog.choices import EVERYTHING, FIRST_LOOK, Choices, from_words
from artwall.catalog.curation import without_a_match

Place = Literal["first", "chosen", "rest"]

# Where works go in the queue: first the works that a user asked to curate again,
# then those that a user chose, then the rest in the order of the wall.
FIRST, CHOSEN, REST = 0, 1, 2
PLACES: dict[Place, int] = {"first": FIRST, "chosen": CHOSEN, "rest": REST}
# A work has a value that came from a source. The Curator left none on a work that it did
# not curate, so there a user took it from a lookup.
_HAS_FOUND = (
    "EXISTS (SELECT 1 FROM json_each(origins, '$.fields')"
    " WHERE json_extract(value, '$.type') = 'source')"
)
# How often a work is tried before the Curator gives up on it.
MOST_TRIES = 3


@dataclass(frozen=True)
class Queued:
    """A work that the Curator is to curate now."""

    artwork_id: str
    # What it is to look at.
    choices: Choices
    # How often it tried before, and failed.
    tries: int


def _combined(stored: str | None, new: Choices | None) -> str | None:
    """Combine what to look at: None, for everything, wins."""
    if stored is None or new is None:
        return None
    both = from_words(json.loads(stored)).combined_with(new)
    return None if both == EVERYTHING else json.dumps(both.as_words())


def add(
    connection: sqlite3.Connection,
    artwork_ids: Sequence[str],
    place: Place,
    choices: Choices | None,
) -> int:
    """Queue works of art, all at once, and return how many are now waiting.

    A work that waits already is not added twice: it moves up to the place, and
    its choices are combined. Works that are no art are left out. Without choices, all
    of it is looked at, and only in the first place does a user ask for that again.
    """
    rank = PLACES[place]
    # The rest goes in the order of the wall alone.
    added = 0
    if rank != REST:
        added = connection.execute(
            "SELECT coalesce(max(added), 0) + 1 FROM curator_queue WHERE place = ?",
            (rank,),
        ).fetchone()[0]
    count = 0
    for artwork_id in artwork_ids:
        art = connection.execute(
            f"SELECT curation_status, {_HAS_FOUND} AS has_found FROM artworks"
            " WHERE id = ? AND kind = 'art'",
            (artwork_id,),
        ).fetchone()
        if art is None:
            continue
        wanted = choices
        if choices is None and place != "first" and art["has_found"]:
            wanted = FIRST_LOOK
        stored = connection.execute(
            "SELECT place, added, choices FROM curator_queue WHERE artwork_id = ?",
            (artwork_id,),
        ).fetchone()
        if stored is None:
            connection.execute(
                "INSERT INTO curator_queue"
                " (artwork_id, place, added, choices, earlier) VALUES (?, ?, ?, ?, ?)",
                (artwork_id, rank, added, _combined("[]", wanted), art[0]),
            )
        else:
            moves = rank < stored["place"] or place == "first"
            # A user who asks again gets three new tries.
            connection.execute(
                "UPDATE curator_queue SET place = ?, added = ?, choices = ?,"
                " tries = CASE WHEN ? THEN 0 ELSE tries END WHERE artwork_id = ?",
                (
                    rank if moves else stored["place"],
                    added if moves else stored["added"],
                    _combined(stored["choices"], wanted),
                    place == "first",
                    artwork_id,
                ),
            )
        connection.execute(
            "UPDATE artworks SET curation_status = 'waiting' WHERE id = ?",
            (artwork_id,),
        )
        count += 1
    return count


def add_not_curated(connection: sqlite3.Connection) -> int:
    """Queue all art that is not curated, as the rest. Such art that waits already
    is curated in full."""
    for artwork_id, choices, has_found in connection.execute(
        f"SELECT artwork_id, choices, {_HAS_FOUND} FROM curator_queue"
        " JOIN artworks ON id = artwork_id"
        " WHERE earlier = 'not-curated' AND choices IS NOT NULL"
    ).fetchall():
        connection.execute(
            "UPDATE curator_queue SET choices = ? WHERE artwork_id = ?",
            (_combined(choices, FIRST_LOOK if has_found else None), artwork_id),
        )
    cursor = connection.execute(
        f"""
        INSERT OR IGNORE INTO curator_queue (artwork_id, place, added, choices)
        SELECT id, ?, 0, CASE WHEN {_HAS_FOUND} THEN ? END FROM artworks
        WHERE kind = 'art' AND curation_status = 'not-curated'
        """,
        (REST, json.dumps(FIRST_LOOK.as_words())),
    )
    connection.execute(
        "UPDATE artworks SET curation_status = 'waiting'"
        " WHERE id IN (SELECT artwork_id FROM curator_queue)"
    )
    return cursor.rowcount


def take(
    connection: sqlite3.Connection, most: int, leave_out: Collection[str] = ()
) -> list[Queued]:
    """Mark the next works that are not busy as busy, and return them in order,
    without some that wait for something else."""
    taken = [
        Queued(
            artwork_id,
            EVERYTHING if choices is None else from_words(json.loads(choices)),
            tries,
        )
        for artwork_id, choices, tries in connection.execute(
            """
            SELECT q.artwork_id, q.choices, q.tries FROM curator_queue AS q
            JOIN artworks AS a ON a.id = q.artwork_id
            WHERE q.busy = 0
                AND q.artwork_id NOT IN (SELECT value FROM json_each(?))
            ORDER BY q.place, q.added, a.catalog_order
            LIMIT ?
            """,
            (json.dumps(list(leave_out)), most),
        )
    ]
    connection.executemany(
        "UPDATE curator_queue SET busy = 1 WHERE artwork_id = ?",
        [(work.artwork_id,) for work in taken],
    )
    return taken


def still_waiting(
    connection: sqlite3.Connection, artwork_ids: Collection[str]
) -> set[str]:
    """Return those of the works that are in the queue."""
    return {
        artwork_id
        for (artwork_id,) in connection.execute(
            "SELECT artwork_id FROM curator_queue"
            " WHERE artwork_id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(artwork_ids)),),
        )
    }


def current_id(connection: sqlite3.Connection, artwork_id: str) -> str:
    """Return the Artwork ID that a work has now, after its file changed."""
    row = connection.execute(
        "SELECT artwork_id FROM former_ids WHERE former_id = ?", (artwork_id,)
    ).fetchone()
    return artwork_id if row is None else str(row[0])


def release(connection: sqlite3.Connection, artwork_id: str) -> None:
    """Let a busy work wait again, as it was."""
    connection.execute(
        "UPDATE curator_queue SET busy = 0 WHERE artwork_id = ?",
        (current_id(connection, artwork_id),),
    )


def fail(connection: sqlite3.Connection, artwork_id: str, reason: str) -> bool:
    """Count a failed try. After the last one, the work leaves the queue as Unable
    to match, with the reason as its notes. Return whether it left."""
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
    connection.execute(
        "UPDATE artworks SET curation_status = ?, curators_notes = ?"
        " WHERE id = ? AND curation_status = 'waiting'",
        (status, reason, artwork_id),
    )
    return True


def earlier_status(
    connection: sqlite3.Connection, artwork_id: str
) -> CurationStatus | None:
    """Return the status that a work had before it waited, or None when it does
    not wait."""
    row = connection.execute(
        "SELECT earlier FROM curator_queue WHERE artwork_id = ?", (artwork_id,)
    ).fetchone()
    status: CurationStatus | None = None if row is None else row["earlier"]
    return status


def leave_queue(connection: sqlite3.Connection, artwork_id: str) -> None:
    """Take a work out of the queue, once it is done."""
    connection.execute(
        "DELETE FROM curator_queue WHERE artwork_id = ?",
        (current_id(connection, artwork_id),),
    )


def copy_entries(
    connection: sqlite3.Connection, copied: Iterable[tuple[str, str]]
) -> None:
    """Let the artworks that copies became wait like the ones that they were copies
    of, each after that one."""
    connection.executemany(
        "INSERT OR REPLACE INTO curator_queue (artwork_id, place, added, choices,"
        " earlier) SELECT ?, place, added, choices, earlier FROM curator_queue"
        " WHERE artwork_id = ?",
        [(new, old) for old, new in copied],
    )


def was_started(connection: sqlite3.Connection) -> bool:
    """Tell whether the Curator's first run was started."""
    row = connection.execute("SELECT started FROM curator_run").fetchone()
    return bool(row["started"])


def follow_scan(
    connection: sqlite3.Connection,
    new_ids: Sequence[str],
    goes_on: Mapping[str, str],
    copied: Iterable[tuple[str, str]],
    returned: Collection[str],
) -> None:
    """Follow a published scan: works that changed keep their place, with new tries,
    and once the first run has started, new art joins the queue. So does art that was
    missing and is not curated, and art without a match whose picture changed: the
    Curator may have seen a damaged one. Then tidy it up."""
    connection.executemany(
        "UPDATE curator_queue SET artwork_id = ?, tries = 0 WHERE artwork_id = ?",
        [(new_id, previous_id) for previous_id, new_id in goes_on.items()],
    )
    if was_started(connection):
        back = [one for one in returned if _has_status(connection, one, "not-curated")]
        changed = [
            one
            for one in (*goes_on.values(), *(new for _, new in copied))
            if _has_status(connection, one, "unable-to-match")
        ]
        add(connection, [*new_ids, *back, *changed], "rest", None)
    tidy(connection)


def _has_status(
    connection: sqlite3.Connection, artwork_id: str, status: CurationStatus
) -> bool:
    row = connection.execute(
        "SELECT 1 FROM artworks WHERE id = ? AND curation_status = ?",
        (artwork_id, status),
    ).fetchone()
    return row is not None


def tidy(connection: sqlite3.Connection, artwork_id: str | None = None) -> None:
    """Keep only art that waits in the queue, of all works or of one.

    Works that are gone, no art any more, or that a user checked leave it, and a
    work that waited and is no art any more is Not curated again, without a match.
    """
    only = "" if artwork_id is None else " AND id = :id"
    connection.execute(
        "UPDATE artworks SET curation_status = 'not-curated', match_not_confirmed = 0"
        f" WHERE curation_status = 'waiting' AND kind != 'art'{only}",
        {"id": artwork_id},
    )
    only = "" if artwork_id is None else " AND artwork_id = :id"
    connection.execute(
        "DELETE FROM curator_queue WHERE NOT EXISTS (SELECT 1 FROM artworks"
        " WHERE id = curator_queue.artwork_id AND kind = 'art'"
        f" AND curation_status = 'waiting'){only}",
        {"id": artwork_id},
    )
