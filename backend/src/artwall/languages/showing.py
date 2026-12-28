"""The one rule for which text shows, for everything that has one in several
languages."""

from __future__ import annotations

from collections.abc import Mapping

from artwall.languages.offered import ENGLISH, NOT_KNOWN


def language_to_show(texts: Mapping[str, str], chosen: str) -> str | None:
    """Return the language of the text that shows, or None when there is nothing to
    show.

    That is the chosen language, English, any other in the order of their codes, and
    last a text whose language is not known. An empty text was cleared there: in the
    chosen language it shows as empty, and elsewhere it is passed over."""
    if chosen in texts:
        return chosen
    others = sorted(texts, key=lambda one: (one != ENGLISH, one == NOT_KNOWN, one))
    return next((one for one in others if texts[one]), None)
