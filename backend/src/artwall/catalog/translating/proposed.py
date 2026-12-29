"""What the suggestions for the lists and the proposal that wait for the user lack in a
language, and keeping what the Curator made of them, in SQL that runs in the caller's
transaction.

The Curator wrote them from the art as it was then. So the parts that name something
hidden since are left out, by the same rule as its notes on a work (for_curator/)."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Iterator, Sequence
from dataclasses import replace

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.for_curator.hidden_names import HiddenNames
from artwall.catalog.lists.proposing.proposal import (
    Proposal,
    store_proposal,
    waiting_proposal,
)
from artwall.catalog.lists.proposing.proposed import (
    ProposedEntry,
    ProposedLists,
    ProposedTexts,
)
from artwall.catalog.lists.proposing.suggestion_texts import keep_suggestion_texts
from artwall.catalog.lists.proposing.suggestions import (
    shown_suggestions,
    waiting_suggestions,
)
from artwall.catalog.translating.names import (
    GivenName,
    LackingName,
    Original,
    ProposedKey,
)
from artwall.core.text import tidy_name


def proposed_lacking(
    connection: sqlite3.Connection, language: str, hidden: HiddenNames
) -> list[LackingName]:
    """Return what the suggestions and the proposal that wait lack in a language, as far
    as the Curator may hear of it."""
    found = []
    for key, entry in _waiting(connection).items():
        if hidden.are_in(entry.name):
            continue
        there = entry.texts_in(key.list_name, language)
        about = entry.description
        tells = {
            "sentence": there.description is None and not hidden.are_in(about),
            "reason": there.reason is None and not hidden.are_in(entry.reason),
        }
        one = LackingName(
            key,
            key.list_name,
            entry.name if there.name is None else there.name,
            entry.language if there.name is None else language,
            lacks_name=there.name is None,
            sentence=Original(about, entry.language) if tells["sentence"] else None,
            reason=Original(entry.reason, entry.reason_language)
            if tells["reason"]
            else None,
        )
        if not one.is_done:
            found.append(one)
    return found


def has_proposed(connection: sqlite3.Connection) -> bool:
    """Tell whether anything waits, before what is hidden is read for it."""
    found = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM list_suggestions WHERE NOT dismissed)"
        " OR EXISTS (SELECT 1 FROM list_proposal WHERE proposal IS NOT NULL)"
    )
    return bool(found.fetchone()[0])


def _waiting(connection: sqlite3.Connection) -> dict[ProposedKey, ProposedEntry]:
    """Return all that waits, but for the suggestions for works that are all hidden."""
    only_hidden = {
        (list_name, key)
        for list_name, key in connection.execute(
            "SELECT list_name, name_key FROM list_suggestion_works AS one"
            " GROUP BY list_name, name_key HAVING NOT max(EXISTS (SELECT 1"
            " FROM artworks WHERE id = one.artwork_id AND kind = 'art'))"
        )
    }
    found = {
        ProposedKey("suggestion", list_name, name_key(entry.name)): entry
        for list_name, entry in _entries(waiting_suggestions(connection))
        if (list_name, name_key(entry.name)) not in only_hidden
    }
    if proposal := waiting_proposal(connection):
        for list_name, entry in _entries(proposal.lists):
            found[ProposedKey("proposal", list_name, name_key(entry.name))] = entry
    return found


def _entries(lists: ProposedLists) -> Iterator[tuple[ListName, ProposedEntry]]:
    for list_name, entries in lists.items():
        for entry in entries:
            yield list_name, entry


def hides_proposed(
    connection: sqlite3.Connection,
    told: dict[ProposedKey, frozenset[str]],
    hidden: HiddenNames,
) -> bool:
    """Tell whether the Curator may not hear any more of something that it was told: a
    suggestion that is gone or dismissed, or words that name something hidden."""
    if not told:
        return False
    return not _waiting(connection).keys() >= told.keys() or any(
        hidden.are_in(text) for texts in told.values() for text in texts
    )


def keep_proposed(
    connection: sqlite3.Connection, language: str, given: Sequence[GivenName]
) -> bool:
    """Keep what the Curator made of suggestions and of the proposal, where they still
    are what it translated. Return whether anything changed.

    A name that another one that waits shows in the language stays as it was, so that
    the user can tell the two apart."""
    waiting = _waiting(connection)
    in_proposal: dict[ProposedKey, ProposedTexts] = {}
    changed = False
    for one in given:
        key = one.of.key
        assert isinstance(key, ProposedKey)
        entry = waiting.get(key)
        if entry is None:
            continue
        texts = _texts_of(entry, one)
        if texts == ProposedTexts():
            continue
        changed = True
        if texts.name and name_key(texts.name) in _names_beside(
            connection, key, language, in_proposal
        ):
            texts = replace(texts, name=entry.name)
        there = entry.translations.get(language, ProposedTexts()).with_more(texts)
        if key.source == "suggestion":
            keep_suggestion_texts(
                connection, key.list_name, key.name_key, language, there
            )
        else:
            in_proposal[key] = there
    if in_proposal and (proposal := waiting_proposal(connection)):
        store_proposal(connection, _translated(proposal, language, in_proposal))
    return changed


def _texts_of(entry: ProposedEntry, given: GivenName) -> ProposedTexts:
    """Return what was made of the texts that an entry still has."""
    sentence, reason = given.of.sentence, given.of.reason
    return ProposedTexts(
        tidy_name(given.name) if given.name and given.of.name == entry.name else None,
        given.sentence if sentence and sentence.text == entry.description else None,
        given.reason if reason and reason.text == entry.reason else None,
    )


def _names_beside(
    connection: sqlite3.Connection,
    key: ProposedKey,
    language: str,
    given: dict[ProposedKey, ProposedTexts],
) -> set[str]:
    """Return the keys of the names that the others in the same list show."""
    if key.source == "suggestion":
        return {
            name_key(shown.name)
            for shown, first in shown_suggestions(connection, language)[key.list_name]
            if name_key(first) != key.name_key
        }
    proposal = waiting_proposal(connection)
    if proposal is None:
        return set()
    names = {
        name_key(one.shown_in(key.list_name, language).name)
        for lists in (proposal.lists, proposal.left_out)
        for one in lists.get(key.list_name, ())
        if name_key(one.name) != key.name_key
    }
    return names | {
        name_key(texts.name)
        for other, texts in given.items()
        if texts.name and other.list_name == key.list_name and other != key
    }


def _translated(
    proposal: Proposal, language: str, given: dict[ProposedKey, ProposedTexts]
) -> Proposal:
    def entry(list_name: ListName, one: ProposedEntry) -> ProposedEntry:
        texts = given.get(ProposedKey("proposal", list_name, name_key(one.name)))
        if texts is None:
            return one
        return replace(one, translations={**one.translations, language: texts})

    return replace(
        proposal,
        lists={
            list_name: tuple(entry(list_name, one) for one in entries)
            for list_name, entries in proposal.lists.items()
        },
        translated_into=tuple(dict.fromkeys((*proposal.translated_into, language))),
    )


def keys_of(names: Collection[LackingName]) -> dict[ProposedKey, frozenset[str]]:
    """Return which of these are only proposed, with the words that tell of them."""
    return {
        one.key: frozenset(
            text
            for text in (
                one.name,
                one.about,
                one.sentence and one.sentence.text,
                one.reason and one.reason.text,
            )
            if text
        )
        for one in names
        if isinstance(one.key, ProposedKey)
    }
