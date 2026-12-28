"""What the Curator proposes for the lists, and keeping it until the user decides."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, find_starter
from artwall.artworks.texts import text_to_show
from artwall.catalog.lists.entries import (
    LIST_NAMES,
    add_entry,
    say,
)
from artwall.catalog.lists.ids import find_entries, forget_unlisted
from artwall.catalog.lists.starters import add_starter_again
from artwall.catalog.lists.suggestions import (
    ProposedEntry,
    ProposedLists,
    suggest,
)
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.texts.language import shown_language
from artwall.languages.offered import ENGLISH


@dataclass(frozen=True)
class Proposal:
    """The complete lists that the Curator proposes, and the starter entries that it
    leaves out."""

    lists: ProposedLists
    left_out: ProposedLists
    # The folders of art that it looked into, of all.
    folders_seen: int
    folders: int
    # The one in which the Curator was asked to write. What a user makes of it is in the
    # same one. An entry that the Curator wrote in another one tells that.
    language: str = ENGLISH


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
        "language": proposal.language,
    }


def _entries_from(payload: dict[str, Any], language: str) -> ProposedLists:
    languages = {"language": language, "reason_language": language}
    return {
        list_name: tuple(
            ProposedEntry(**{**languages, **entry})
            for entry in payload[f"{list_name}s"]
        )
        for list_name in LIST_NAMES
    }


def proposal_from(payload: dict[str, Any]) -> Proposal:
    """Return a proposal that the catalog kept."""
    # One from before Artwall spoke more than one language has none, and neither do the
    # entries of one from before the Curator did.
    language = payload.get("language", ENGLISH)
    return Proposal(
        lists=_entries_from(payload, language),
        left_out=_entries_from(payload["left_out"], language),
        folders_seen=payload["folders_seen"],
        folders=payload["folders"],
        language=language,
    )


def keep_proposal(connection: sqlite3.Connection, proposal: Proposal) -> int | None:
    """Keep a proposal for the user, in place of the one that waited, and return
    None. Once a user has confirmed one, keep only the entries that the lists lack
    as suggestions, and return how many are new."""
    row = connection.execute("SELECT confirmed FROM list_proposal").fetchone()
    if row is not None and row["confirmed"]:
        return suggest(connection, proposal.lists)
    connection.execute(
        "INSERT INTO list_proposal (one, proposal, confirmed) VALUES (1, ?, 0)"
        " ON CONFLICT (one) DO UPDATE SET proposal = excluded.proposal",
        (json.dumps(proposal_payload(proposal)),),
    )
    return None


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


@dataclass(frozen=True)
class Planned(Chosen):
    """A chosen entry with the language that its name and description are in."""

    language: str


ChosenLists = dict[ListName, list[Chosen]]


@dataclass
class Replacement:
    """What confirming a proposal changes in the lists."""

    # By list: the entries to add, and by ID those to give another description and those
    # to remove.
    added: dict[ListName, list[Planned]] = field(default_factory=dict)
    described: dict[ListName, list[tuple[int, Planned]]] = field(default_factory=dict)
    removed: dict[ListName, list[int]] = field(default_factory=dict)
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
    works: Counter[int],
    searches: Counter[int],
) -> Replacement:
    """Work out what replacing the lists with what the user chose of a proposal does.

    An entry that works or saved searches have stays, and so does every entry that
    the user made or changed, which also keeps what it says.
    """
    planned = _in_their_languages(connection, chosen)
    plan = Replacement()
    for list_name in LIST_NAMES:
        kept, plan.added[list_name] = _by_entry(
            connection, list_name, planned[list_name]
        )
        described = plan.described[list_name] = []
        removed = plan.removed[list_name] = []
        texts = read_texts(connection, kept)
        for row in connection.execute(
            "SELECT id, by_user FROM list_entries WHERE list_name = ? AND listed",
            (list_name,),
        ).fetchall():
            entry_id = row["id"]
            one = kept.get(entry_id)
            changes = one is None or one.description != text_to_show(
                texts[entry_id].sentences, one.language
            )
            if row["by_user"]:
                plan.kept_yours += changes
            elif one is not None:
                if changes:
                    described.append((entry_id, one))
            elif works[entry_id] or searches[entry_id]:
                plan.kept_used += 1
            else:
                removed.append(entry_id)
    return plan


def _in_their_languages(
    connection: sqlite3.Connection, chosen: ChosenLists
) -> dict[ListName, list[Planned]]:
    """Return the chosen entries, each in the language that its texts are in, whatever
    Artwall was switched to since: what the Curator wrote and the user left as it was in
    that of the entry, and anything else in that of the proposal."""
    proposal = waiting_proposal(connection)
    if proposal is None:
        proposal = Proposal({}, {}, 0, 0, shown_language(connection))
    languages = {
        (list_name, name_key(one.name), one.description): one.language
        for lists in (proposal.left_out, proposal.lists)
        for list_name, entries in lists.items()
        for one in entries
    }
    return {
        list_name: [
            Planned(
                one.name,
                one.description,
                languages.get(
                    (list_name, name_key(one.name), one.description), proposal.language
                ),
            )
            for one in entries
        ]
        for list_name, entries in chosen.items()
    }


def _by_entry(
    connection: sqlite3.Connection, list_name: ListName, chosen: list[Planned]
) -> tuple[dict[int, Planned], list[Planned]]:
    """Tell which of the chosen ones a list has, by ID, and which ones are new."""
    by_key = {name_key(one.name): one for one in chosen}
    found = find_entries(connection, list_name, by_key)
    listed = {key: entry.id for key, entry in found.items() if entry.listed}
    return (
        {entry_id: by_key[key] for key, entry_id in listed.items()},
        [one for key, one in by_key.items() if key not in listed],
    )


def replace_lists(connection: sqlite3.Connection, plan: Replacement) -> None:
    """Replace the lists as planned, and be done with the proposal."""
    for list_name in LIST_NAMES:
        for entry_id, one in plan.described[list_name]:
            say(connection, entry_id, one.description, CURATOR, one.language)
        connection.executemany(
            "UPDATE list_entries SET listed = 0 WHERE id = ?",
            [(entry_id,) for entry_id in plan.removed[list_name]],
        )
        for one in plan.added[list_name]:
            _add(connection, list_name, one)
    forget_unlisted(connection)
    connection.execute(
        "INSERT INTO list_proposal (one, proposal, confirmed) VALUES (1, NULL, 1)"
        " ON CONFLICT (one) DO UPDATE SET proposal = NULL, confirmed = 1"
    )


def _add(connection: sqlite3.Connection, list_name: ListName, one: Planned) -> None:
    starter = find_starter(list_name, one.name)
    if starter is not None:
        add_starter_again(connection, list_name, starter, one.description, one.language)
        return
    add_entry(
        connection,
        list_name,
        one.name,
        language=one.language,
        origin=CURATOR,
        description=one.description,
        beside_hidden=True,
    )
