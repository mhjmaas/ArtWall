"""Finding words in what a page says, however it writes them."""

from __future__ import annotations

import re

from artwall.artworks.search_text import searchable

_QUOTES = dict.fromkeys(map(ord, '‘’‚‛“”„‟«»‹›′″`´ʼ"'), "'")
_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_SPELLED_ALIKE = str.maketrans({**_QUOTES, **_DASHES})


def folded(text: str) -> str:
    """Return a text without capitals, accents, kinds of quotes and dashes, and extra
    spaces."""
    return " ".join(searchable(text.translate(_SPELLED_ALIKE)).split())


def says(text: str, words: str) -> bool:
    """Tell whether a text has these words as they stand, one after the other."""
    wanted = re.escape(folded(words))
    # Not as a part of another word.
    return bool(wanted) and bool(re.search(rf"(?<!\w){wanted}(?!\w)", folded(text)))


def words_in(text: str) -> set[str]:
    """Return every word and number of a text."""
    return set(re.findall(r"\w+", folded(text)))


def has_all_words(text: str, words: str) -> bool:
    """Tell whether a text has every one of these words, in any place. Without words
    there is nothing to have."""
    wanted = words_in(words)
    return bool(wanted) and wanted <= words_in(text)
