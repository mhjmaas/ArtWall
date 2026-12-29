"""Looking at texts as if what the Curator translated were not there, so that it can be
made again by the very rules for what is missing."""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import Text, Texts
from artwall.artworks.work_reasons import reasons_of, with_reason_at
from artwall.artworks.work_texts import WORK_PARTS, texts_of, with_texts

PartOfWork = Literal["title", "description", "notes", "reasons"]
"""What the Curator can translate again of a work."""


def is_translated_by_curator(text: Text | None) -> bool:
    """Tell whether the Curator made a text from one in another language, or kept that.
    What a source gave, a user typed, or the Curator wrote itself is none."""
    return (
        text is not None
        and bool(text.text)
        and text.origin.type == "curator"
        and text.made_from is not None
    )


def without_translation(texts: Texts, language: str) -> Texts:
    """Return the texts without the one in a language, if the Curator translated it."""
    if not is_translated_by_curator(texts.get(language)):
        return texts
    return {one: text for one, text in texts.items() if one != language}


def as_lacking(
    record: ArtworkRecord, language: str, parts: Collection[PartOfWork]
) -> ArtworkRecord:
    """Return a work without the translations by the Curator of some of its parts.

    A reason keeps the language that the Curator wrote it in first, so any other one is
    a translation."""
    for part in WORK_PARTS:
        texts = texts_of(record, part)
        if part in parts and is_translated_by_curator(texts.get(language)):
            record = with_texts(record, part, without_translation(texts, language))
    if "reasons" not in parts:
        return record
    for where, reason in reasons_of(record).items():
        if language in reason and next(iter(reason)) != language:
            original = {one: words for one, words in reason.items() if one != language}
            record = with_reason_at(record, where, original)
    return record
