"""The quotation marks of each language, and what stands between them."""

from __future__ import annotations

import re

from artwall.languages.words.together import WORDS

# What starts with an apostrophe in some language, as in “’s avonds” and “rock ’n’ roll”.
_CUT_SHORT = r"(?!(?:em|k|m|n|r|s|t|til|twas)\b|\d)"
# Single ones only count around words, because an apostrophe looks the same.
_SINGLE = "|".join(
    rf"(?<!\w){opening}{_CUT_SHORT}(?=\S)((?:[^{both}\n]|(?<=\w)[{both}](?=\w))+)"
    rf"(?<=\S){closing}(?!\w)"
    for opening, closing, both in (("‘", "’", "‘’"), ("'", "'", "'"))
)
# A straight one after a number says inches.
_STRAIGHT = r"(?<![\w\"])\"(?=\S)([^\"\n]+)(?<=\S)\"(?![\w\"])"
_DOUBLE = (
    "„([^„“”\n]+)[“”]",
    "“([^“”\n]+)”",
    "”([^“”\n]+)”",
    "«([^«»\n]+)»",
    "»([^«»\n]+)«",
    _STRAIGHT,
)
_QUOTED = re.compile("|".join((*_DOUBLE, _SINGLE)))


def with_own_marks(text: str, language: str) -> str:
    """Return a text with the quotation marks of a language in place of any others.

    Those within a quotation stay, and so does everything in a language that Artwall is
    not offered in, of which nobody told the marks."""
    words = WORDS.get(language)
    if words is None or words.writing is None:
        return text
    before, after = words.writing.marks
    return _QUOTED.sub(lambda found: f"{before}{_within(found)}{after}", text)


def without_quoted(text: str) -> str:
    """Return a text without its titles and other words between quotation marks."""
    return _QUOTED.sub(" ", text)


def _within(found: re.Match[str]) -> str:
    # The spaces that French has within its marks.
    return next(one for one in found.groups() if one is not None).strip()
