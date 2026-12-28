"""The words that another language has as well, so that finding them is no English that
was left behind. Each says why. Names of works, folders, files, lists, sources, and
Frames are not here, because the walk knows those from Artwall."""

from __future__ import annotations

ANYWHERE = {
    "Artwall": "the name of the app",
    "Frame": "the TV that is called so",
    "PNG": "the name of a format",
    "jpg": "the end of the name of a file",
    "B": "bytes",
    "Tavily": "the name of a service",
    "Access code": "as WikiArt calls it, in English only",
    "Secret code": "as WikiArt calls it, in English only",
    "the bedroom van gogh": "words to try a source with, which knows titles in English",
    "die welle hagemeister": "words to try the web with, and those are in German",
    "data": "an example of what a source answers, for programmers",
}
"""Names that are the same in every language."""

IN: dict[str, dict[str, str]] = {
    "nl": {
        "Auto": "short for automatically in both",
        "Curator": "nl.md: with a capital, as a name",
        "Link": "the same word",
        "Model": "the same word",
        "Polar": "nl.md: the name of a mat",
        "Shadowbox": "nl.md: the name of a mat",
        "Warm": "nl.md: the name of a mat, and the same word",
        "Zoom": "the same word",
        "Filters": "the same word",
        "filter": "as Filters, after a number",
        "filters": "as Filters, after a number",
        "Menu": "the same word",
        "Tag": "nl.md: one word for one thing",
        "Tags": "as Tag",
    },
}
"""What a language has beside those. A new one starts without any, and the walk tells
what may belong here."""


def same_words(language: str) -> set[str]:
    """Return the texts that may be the same as in English."""
    return {*ANYWHERE, *IN.get(language, {})}
