"""Giving an entry of the lists the texts that the Curator translated before it was
added."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from artwall.artworks.origins import CURATOR
from artwall.artworks.texts import Text, is_missing, with_text
from artwall.catalog.lists.proposing.proposed import ProposedTexts
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts


def give_translations(
    connection: sqlite3.Connection,
    entry_id: int,
    made_from: str,
    translations: Mapping[str, ProposedTexts],
) -> None:
    """Give an entry its name and its sentence in the languages in which it lacks them.
    They were made from those in made_from."""
    before = read_texts(connection, [entry_id])[entry_id]
    names, sentences = dict(before.names), dict(before.sentences)
    for language, given in translations.items():
        if given.name and is_missing(names, language):
            names = with_text(names, language, Text(given.name, CURATOR, made_from))
        if given.description and is_missing(sentences, language):
            sentence = Text(given.description, CURATOR, made_from)
            sentences = with_text(sentences, language, sentence)
    after = EntryTexts(names, sentences)
    if after != before:
        replace_texts(connection, entry_id, after)
