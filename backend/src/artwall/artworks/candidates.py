"""The languages of a result that the Curator considered. A candidate has its texts by
language only where its source does not tell the language anyway."""

from __future__ import annotations

from collections.abc import Mapping

from artwall.artworks.origins import Origin
from artwall.artworks.record import Candidate
from artwall.artworks.text_languages import language_told
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.showing import language_to_show


def texts_to_keep(texts: Mapping[str, str], origin: Origin) -> dict[str, str]:
    """Return the texts by language that a candidate keeps beside the one that shows
    first, so that none is stored twice."""
    return {} if texts.keys() == {language_told(origin, NOT_KNOWN)} else dict(texts)


def title_in(candidate: Candidate, chosen: str) -> tuple[str | None, str]:
    """Return the title that shows in a language, and the language that it is in."""
    language = language_to_show(candidate.titles, chosen)
    if language is not None:
        return candidate.titles[language], language
    source = Origin("source", candidate.source, candidate.link)
    return candidate.title, language_told(source, NOT_KNOWN)


def artist_in(candidate: Candidate, chosen: str) -> str | None:
    """Return the name of the artist that shows in a language."""
    language = language_to_show(candidate.artist_names, chosen)
    return candidate.artist if language is None else candidate.artist_names[language]
