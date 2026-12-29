"""What the Curator proposes for the lists, and keeping it until the user decides."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, replace
from typing import Any

from artwall.catalog.lists.entries import LIST_NAMES
from artwall.catalog.lists.proposing.proposed import (
    ProposedEntry,
    ProposedLists,
    ProposedTexts,
)
from artwall.catalog.lists.proposing.suggestions import suggest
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
    # Those into which its entries were translated since.
    translated_into: tuple[str, ...] = ()

    def shown_in(self, language: str) -> Proposal:
        """Return it as it shows in a language, once it was translated into that. Until
        then it stays as the Curator wrote it, or its starter entries alone would be in
        another one."""
        if language not in self.translated_into:
            return self
        return replace(
            self,
            lists=_lists_in(self.lists, language),
            left_out=_lists_in(self.left_out, language),
            language=language,
        )


def _lists_in(lists: ProposedLists, language: str) -> ProposedLists:
    return {
        list_name: tuple(one.shown_in(list_name, language) for one in entries)
        for list_name, entries in lists.items()
    }


def _kept_entries(lists: ProposedLists) -> dict[str, list[dict[str, object]]]:
    return {
        f"{list_name}s": [asdict(entry) for entry in entries]
        for list_name, entries in lists.items()
    }


def _kept(proposal: Proposal) -> dict[str, object]:
    """Return a proposal as the catalog keeps it."""
    return {
        **_kept_entries(proposal.lists),
        "left_out": _kept_entries(proposal.left_out),
        "folders_seen": proposal.folders_seen,
        "folders": proposal.folders,
        "language": proposal.language,
        "translated_into": proposal.translated_into,
    }


def _entries_from(payload: dict[str, Any], language: str) -> ProposedLists:
    languages = {"language": language, "reason_language": language}
    return {
        list_name: tuple(
            ProposedEntry(
                **{
                    **languages,
                    **entry,
                    "translations": {
                        code: ProposedTexts(**texts)
                        for code, texts in entry.get("translations", {}).items()
                    },
                }
            )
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
        translated_into=tuple(payload.get("translated_into", ())),
    )


def keep_proposal(connection: sqlite3.Connection, proposal: Proposal) -> int | None:
    """Keep a proposal for the user, in place of the one that waited, and return
    None. Once a user has confirmed one, keep only the entries that the lists lack
    as suggestions, and return how many are new."""
    row = connection.execute("SELECT confirmed FROM list_proposal").fetchone()
    if row is not None and row["confirmed"]:
        return suggest(connection, proposal.lists)
    store_proposal(connection, proposal)
    return None


def store_proposal(connection: sqlite3.Connection, proposal: Proposal) -> None:
    """Have a proposal wait for the user, in place of the one that did."""
    connection.execute(
        "INSERT INTO list_proposal (one, proposal, confirmed) VALUES (1, ?, 0)"
        " ON CONFLICT (one) DO UPDATE SET proposal = excluded.proposal",
        (json.dumps(_kept(proposal)),),
    )


def dismiss_proposal(connection: sqlite3.Connection) -> None:
    """Be done with the proposal that waits, and leave the lists as they are."""
    connection.execute("UPDATE list_proposal SET proposal = NULL")


def waiting_proposal(connection: sqlite3.Connection) -> Proposal | None:
    """Return the proposal that waits for the user, if one does."""
    row = connection.execute("SELECT proposal FROM list_proposal").fetchone()
    if row is None or row["proposal"] is None:
        return None
    return proposal_from(json.loads(row["proposal"]))
