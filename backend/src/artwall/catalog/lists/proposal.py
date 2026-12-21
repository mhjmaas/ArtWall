"""What the Curator proposes for the lists, and keeping it until the user decides."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from typing import Any

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.entries import LIST_NAMES, NameCounts, add_entry

ProposedLists = dict[ListName, tuple["ProposedEntry", ...]]


@dataclass(frozen=True)
class ProposedEntry:
    """A style, tag, or collection that the Curator proposes."""

    name: str
    # What belongs here, in a sentence.
    description: str
    # Why it fits the art, such as "From the folder By Style / Impressionism".
    reason: str
    # It is one of the starter lists'.
    starter: bool


@dataclass(frozen=True)
class Proposal:
    """The complete lists that the Curator proposes, and the starter entries that it
    leaves out."""

    lists: ProposedLists
    left_out: ProposedLists
    # The folders of art that it looked into, of all.
    folders_seen: int
    folders: int


def entries_payload(lists: ProposedLists) -> dict[str, list[dict[str, object]]]:
    """Return proposed entries by list, as the API answers them."""
    return {
        f"{list_name}s": [asdict(entry) for entry in entries]
        for list_name, entries in lists.items()
    }


def proposal_payload(proposal: Proposal) -> dict[str, object]:
    """Return a proposal as the API answers it, and as the catalog keeps it."""
    return {
        **entries_payload(proposal.lists),
        "left_out": entries_payload(proposal.left_out),
        "folders_seen": proposal.folders_seen,
        "folders": proposal.folders,
    }


def _entries_from(payload: dict[str, Any]) -> ProposedLists:
    return {
        list_name: tuple(ProposedEntry(**entry) for entry in payload[f"{list_name}s"])
        for list_name in LIST_NAMES
    }


def proposal_from(payload: dict[str, Any]) -> Proposal:
    """Return a proposal that the catalog kept."""
    return Proposal(
        lists=_entries_from(payload),
        left_out=_entries_from(payload["left_out"]),
        folders_seen=payload["folders_seen"],
        folders=payload["folders"],
    )


def keep_proposal(connection: sqlite3.Connection, proposal: Proposal) -> int | None:
    """Keep a proposal for the user, in place of the one that waited, and return
    None. Once a user has confirmed one, keep only the entries that the lists lack
    as suggestions, and return how many are new."""
    row = connection.execute("SELECT confirmed FROM list_proposal").fetchone()
    if row is not None and row["confirmed"]:
        return _suggest(connection, proposal.lists)
    connection.execute(
        "INSERT INTO list_proposal (one, proposal, confirmed) VALUES (1, ?, 0)"
        " ON CONFLICT (one) DO UPDATE SET proposal = excluded.proposal",
        (json.dumps(proposal_payload(proposal)),),
    )
    return None


def _suggest(connection: sqlite3.Connection, lists: ProposedLists) -> int:
    """Suggest the entries that neither the lists nor the suggestions have."""
    return sum(
        connection.execute(
            "INSERT INTO list_suggestions (list_name, name_key, name, description,"
            " reason, starter, dismissed) SELECT ?, ?, ?, ?, ?, ?, 0"
            " WHERE NOT EXISTS (SELECT 1 FROM list_entries"
            " WHERE list_name = ? AND name_key = ?)"
            " ON CONFLICT DO NOTHING",
            (
                list_name,
                name_key(entry.name),
                entry.name,
                entry.description,
                entry.reason,
                entry.starter,
                list_name,
                name_key(entry.name),
            ),
        ).rowcount
        for list_name, entries in lists.items()
        for entry in entries
    )


def add_suggestion(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> bool:
    """Add a suggestion to its list, or tell that there is no such suggestion."""
    row = connection.execute(
        "DELETE FROM list_suggestions WHERE list_name = ? AND name_key = ?"
        " AND NOT dismissed RETURNING name, description",
        (list_name, name_key(name)),
    ).fetchone()
    if row is None:
        return False
    add_entry(
        connection, list_name, row["name"], description=row["description"], by_user=True
    )
    return True


def dismiss_suggestion(
    connection: sqlite3.Connection, list_name: ListName, name: str
) -> bool:
    """Dismiss a suggestion for good, or tell that there is no such suggestion."""
    return bool(
        connection.execute(
            "UPDATE list_suggestions SET dismissed = 1"
            " WHERE list_name = ? AND name_key = ? AND NOT dismissed",
            (list_name, name_key(name)),
        ).rowcount
    )


def waiting_suggestions(connection: sqlite3.Connection) -> ProposedLists:
    """Return the suggestions that wait for the user, in the order of their names."""
    found: dict[ListName, list[ProposedEntry]] = {name: [] for name in LIST_NAMES}
    for row in connection.execute(
        "SELECT * FROM list_suggestions WHERE NOT dismissed ORDER BY name_key"
    ):
        found[row["list_name"]].append(
            ProposedEntry(
                row["name"], row["description"], row["reason"], bool(row["starter"])
            )
        )
    return {name: tuple(entries) for name, entries in found.items()}


def dismiss_proposal(connection: sqlite3.Connection) -> None:
    """Be done with the proposal that waits, and leave the lists as they are."""
    connection.execute("UPDATE list_proposal SET proposal = NULL")


def waiting_proposal(connection: sqlite3.Connection) -> Proposal | None:
    """Return the proposal that waits for the user, if one does."""
    row = connection.execute("SELECT proposal FROM list_proposal").fetchone()
    if row is None or row["proposal"] is None:
        return None
    return proposal_from(json.loads(row["proposal"]))


@dataclass(frozen=True)
class Chosen:
    """An entry that the user keeps of a proposal, with what they made of it."""

    name: str
    description: str


ChosenLists = dict[ListName, list[Chosen]]


@dataclass
class Replacement:
    """What confirming a proposal changes in the lists."""

    # By list: the entries to add, and to give another description, by key.
    added: dict[ListName, list[Chosen]] = field(default_factory=dict)
    described: dict[ListName, list[tuple[str, str]]] = field(default_factory=dict)
    removed: dict[ListName, list[str]] = field(default_factory=dict)
    # How many entries stay as they are, though the user's choice differs: because
    # works or saved searches have them, or because the user made or changed them.
    kept_used: int = 0
    kept_yours: int = 0

    def counts(self) -> dict[str, int]:
        """Return how many entries each change is about, of all lists."""
        return {
            "added": sum(map(len, self.added.values())),
            "described": sum(map(len, self.described.values())),
            "removed": sum(map(len, self.removed.values())),
            "kept_used": self.kept_used,
            "kept_yours": self.kept_yours,
        }


def plan_replacement(
    connection: sqlite3.Connection,
    chosen: ChosenLists,
    works: NameCounts,
    searches: NameCounts,
) -> Replacement:
    """Work out what replacing the lists with what the user chose of a proposal does.

    An entry that works or saved searches have stays, and so does every entry that
    the user made or changed, which also keeps what it says.
    """
    plan = Replacement()
    for list_name in LIST_NAMES:
        kept = {name_key(one.name): one for one in chosen[list_name]}
        described = plan.described[list_name] = []
        removed = plan.removed[list_name] = []
        for row in connection.execute(
            "SELECT name_key, description, by_user FROM list_entries"
            " WHERE list_name = ?",
            (list_name,),
        ).fetchall():
            key = row["name_key"]
            one = kept.pop(key, None)
            changes = one is None or one.description != row["description"]
            if row["by_user"]:
                plan.kept_yours += changes
            elif one is not None:
                if changes:
                    described.append((key, one.description))
            elif works[list_name][key] or searches[list_name][key]:
                plan.kept_used += 1
            else:
                removed.append(key)
        plan.added[list_name] = list(kept.values())
    return plan


def replace_lists(connection: sqlite3.Connection, plan: Replacement) -> None:
    """Replace the lists as planned, and be done with the proposal."""
    for list_name in LIST_NAMES:
        connection.executemany(
            "UPDATE list_entries SET description = ?"
            " WHERE list_name = ? AND name_key = ?",
            [
                (description, list_name, key)
                for key, description in plan.described[list_name]
            ],
        )
        connection.executemany(
            "DELETE FROM list_entries WHERE list_name = ? AND name_key = ?",
            [(list_name, key) for key in plan.removed[list_name]],
        )
        for one in plan.added[list_name]:
            add_entry(connection, list_name, one.name, description=one.description)
    connection.execute(
        "INSERT INTO list_proposal (one, proposal, confirmed) VALUES (1, NULL, 1)"
        " ON CONFLICT (one) DO UPDATE SET proposal = NULL, confirmed = 1"
    )
