"""Whether a work still lacks a text in the language that it was curated in, which the
Curator then translates right away, in one short task."""

from __future__ import annotations

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import text_to_translate
from artwall.artworks.work_texts import texts_of
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import Curation
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.telling import known_language


def language_lacking(
    record: ArtworkRecord, curation: Curation, choices: Choices, *, has_switched: bool
) -> str | None:
    """Return the language of a run that saved a work, when it is worth asking the model
    once more, or None.

    That is only for a description that somebody else gave, or an earlier run, and that
    is in another language: one from a sidecar, or one that a user typed. The title was
    settled while curating, and what this run wrote in a wrong language was asked for
    twice, so those are left to an order.

    Of a short text nobody can tell the language but the model, which then translates it
    or says that it needs nothing. That is only asked for who has switched the language:
    who uses one would pay for each of those."""
    if "details" not in choices.parts:
        return None
    language = curation.language
    found = text_to_translate(texts_of(record, "description"), language)
    if found is None:
        return None
    place, original = found
    written_now, _ = curation.fields.get("description", (None, None))
    if original.text == written_now:
        return None
    is_in = known_language(original.text, place)
    if is_in == language or (is_in == NOT_KNOWN and not has_switched):
        return None
    return language
