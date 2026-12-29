"""What a result gives a work in each language, by the languages that its source marks:
at a match of the Curator, and when a user takes it over."""

from __future__ import annotations

from collections.abc import Mapping

from artwall.artworks.artists.told import ToldArtist
from artwall.artworks.origins import Origin
from artwall.artworks.text_languages import language_told
from artwall.languages.offered import ENGLISH, NOT_KNOWN, OFFERED
from artwall.lookup.results.recent import FoundResult

_REPEATED_FROM = frozenset((*OFFERED, NOT_KNOWN, "de", "fr", "es", "it"))
"""The languages in which an original title is mostly found. That a smaller one has the
same words shows nothing, because it often took them over. Of 200 well-known paintings
that would drop 7 Dutch titles, and those of the best known: "De Nachtwacht",
"De sterrennacht"."""


def titles_to_keep(found: FoundResult) -> dict[str, str]:
    """Return the titles of a result that a work keeps, by language: the one that it
    shows, and those in the languages that Artwall offers.

    One that is exactly the same in another language, of those in which original titles
    are, is left out. It can be right, but Wikidata often repeats an original title, so
    the Curator decides about it."""
    title = found.result.title
    if title is None:
        return {}
    language = title_language(found)
    kept = {language: title}
    titles = found.result.titles
    for one in OFFERED:
        others = {title, *(titles.get(other) for other in _REPEATED_FROM - {one})}
        if one != language and one in titles and titles[one] not in others:
            kept[one] = titles[one]
    return _with_unknown_as_english(kept)


def titles_of(found: FoundResult) -> dict[str, str]:
    """Return the titles of a result in the languages that Artwall offers, and the one
    that it shows.

    Unlike titles_to_keep, one that is the same in another language is there too: a user
    who takes a result over has looked at it, and the Curator has nothing to decide."""
    return _in_offered(title_language(found), found.result.title, found.result.titles)


def descriptions_of(found: FoundResult) -> dict[str, str]:
    """Return its descriptions likewise."""
    result = found.result
    language = description_language(found)
    return _in_offered(language, result.description, result.descriptions)


def title_language(found: FoundResult) -> str:
    """Return the language of the title that a result shows."""
    return _language_of(
        found.result.title, found.result.titles, found.origin_of("title")
    )


def description_language(found: FoundResult) -> str:
    """Return the language of the description that a result shows."""
    return _language_of(
        found.result.description,
        found.result.descriptions,
        found.origin_of("description"),
    )


def artist_told(found: FoundResult, *, is_certain: bool) -> ToldArtist | None:
    """Return what a result tells about the artist of its work, or None without one.
    Whoever asks knows whether it certainly is the same work."""
    result, origin = found.result, found.origin_of("artist")
    if result.artist is None:
        return None
    names = result.artist_names or {_language_told(origin): result.artist}
    return ToldArtist(names, origin, result.artist_id, is_certain)


def _in_offered(
    language: str, shown: str | None, texts: Mapping[str, str]
) -> dict[str, str]:
    if shown is None:
        return {}
    offered = {one: texts[one] for one in OFFERED if one in texts}
    return _with_unknown_as_english({language: shown, **offered})


def _with_unknown_as_english(texts: Mapping[str, str]) -> dict[str, str]:
    """Return the texts of a result with one for which no language is told as English
    beside others. It would give way to every other one, also for somebody who always
    saw it in English."""
    if NOT_KNOWN not in texts or len(texts) == 1:
        return dict(texts)
    known = {one: text for one, text in texts.items() if one != NOT_KNOWN}
    return {ENGLISH: texts[NOT_KNOWN], **known}


def _language_of(text: str | None, texts: Mapping[str, str], origin: Origin) -> str:
    # The one that shows is the first of those with the same words.
    marked = (language for language, one in texts.items() if one == text)
    return next(marked, None) or _language_told(origin)


def _language_told(origin: Origin) -> str:
    return language_told(origin, NOT_KNOWN)
