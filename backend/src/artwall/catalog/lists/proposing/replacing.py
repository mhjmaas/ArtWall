"""Replacing the lists with what a user chose of the Curator's proposal."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from itertools import product
from typing import NamedTuple

from artwall.artworks.origins import CURATOR
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName, find_starter
from artwall.artworks.texts import text_to_show
from artwall.catalog.lists.entries import LIST_NAMES, add_entry, find_entry, say
from artwall.catalog.lists.ids import find_entries, forget_unlisted
from artwall.catalog.lists.proposing.proposal import Proposal, waiting_proposal
from artwall.catalog.lists.proposing.proposed import ProposedEntry, ProposedTexts
from artwall.catalog.lists.proposing.translated import give_translations
from artwall.catalog.lists.starters import add_starter_again
from artwall.catalog.lists.texts import read_texts
from artwall.catalog.texts.language import shown_language


@dataclass(frozen=True)
class Chosen:
    """An entry that the user keeps of a proposal, with what they made of it."""

    name: str
    description: str


@dataclass(frozen=True)
class Planned(Chosen):
    """A chosen entry with the languages of its name and of its description, and what
    both are in others."""

    language: str
    description_language: str
    translations: Mapping[str, ProposedTexts] = field(default_factory=dict)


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
    page: str | None = None,
) -> Replacement:
    """Work out what replacing the lists with what the user chose of a proposal does.
    Page is the language in which they saw it.

    An entry that works or saved searches have stays, and so does every entry that
    the user made or changed, which also keeps what it says.
    """
    planned = _in_their_languages(connection, chosen, page)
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
                texts[entry_id].sentences, one.description_language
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
    connection: sqlite3.Connection, chosen: ChosenLists, page: str | None
) -> dict[ListName, list[Planned]]:
    """Return the chosen entries, each in the language that its texts are in, whatever
    Artwall was switched to since: what the Curator wrote and the user left as it was in
    that of the entry, and anything else in that of the proposal as the page had it."""
    proposal = waiting_proposal(connection)
    if proposal is None:
        proposal = Proposal({}, {}, 0, 0, shown_language(connection))
    return {
        list_name: [
            _planned(list_name, one, proposal, page or proposal.language)
            for one in entries
        ]
        for list_name, entries in chosen.items()
    }


def _planned(
    list_name: ListName, one: Chosen, proposal: Proposal, page: str
) -> Planned:
    """Tell which entry of the proposal one is that the user chose. By its name it is
    that, in every language, also when the user wrote another description. With another
    name it is one of their own."""
    there = next(
        (
            shown
            for shown in _shown_entries(list_name, proposal, page)
            if name_key(shown.name) == name_key(one.name)
            and (shown.description == one.description or shown.entry.translations)
        ),
        None,
    )
    if there is None:
        return Planned(one.name, one.description, page, page)
    entry = there.entry
    if there.description == one.description:
        return Planned(
            entry.name,
            entry.description,
            entry.language,
            entry.language,
            entry.translations,
        )
    return Planned(
        entry.name,
        one.description,
        entry.language,
        there.language,
        _names_alone(entry),
    )


class _Shown(NamedTuple):
    """An entry of the proposal as it shows in a language."""

    name: str
    description: str
    language: str
    entry: ProposedEntry


def _shown_entries(
    list_name: ListName, proposal: Proposal, page: str
) -> Iterator[_Shown]:
    """Return the entries of a list, first as the page had them and then as they are in
    other languages."""
    languages = dict.fromkeys([page, proposal.language, *proposal.translated_into])
    for language, lists in product(languages, (proposal.lists, proposal.left_out)):
        for entry in lists.get(list_name, ()):
            is_shown = language in proposal.translated_into
            now = entry.shown_in(list_name, language) if is_shown else entry
            yield _Shown(now.name, now.description, language, entry)


def _names_alone(entry: ProposedEntry) -> dict[str, ProposedTexts]:
    return {
        language: ProposedTexts(name=texts.name)
        for language, texts in entry.translations.items()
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
            language = one.description_language
            say(connection, entry_id, one.description, CURATOR, language)
            give_translations(connection, entry_id, language, one.translations)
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
        add_starter_again(
            connection, list_name, starter, one.description, one.description_language
        )
    elif not add_entry(
        connection,
        list_name,
        one.name,
        language=one.language,
        origin=CURATOR,
        beside_hidden=True,
    ):
        return
    added = find_entry(connection, list_name, one.name)
    if added is None:
        return
    if starter is None:
        say(connection, added.id, one.description, CURATOR, one.description_language)
    give_translations(connection, added.id, one.language, one.translations)
