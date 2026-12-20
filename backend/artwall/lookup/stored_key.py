"""Keeping a key out of what a source answers, because some repeat it in links."""

from __future__ import annotations

import re
from html import unescape
from urllib.parse import unquote

# A shorter key may be a part of ordinary words, so it has to stand by itself.
_LONG_KEY = 8


class StoredKey:
    """Finds a key in text, also when it is written as in an address or a page."""

    def __init__(self, key: str | None) -> None:
        pattern = re.escape(key or "")
        if len(key or "") < _LONG_KEY:
            pattern = rf"(?<![A-Za-z0-9]){pattern}(?![A-Za-z0-9])"
        self._pattern = re.compile(pattern) if key else None

    def is_in(self, text: str) -> bool:
        """Tell whether the text has the key."""
        if self._pattern is None:
            return False
        decoded = unescape(text)
        spellings = (text, decoded, unquote(decoded))
        return any(map(self._pattern.search, spellings))

    def taken_out_of(self, data: object) -> object:
        """Return JSON data without the names and values that have the key."""
        if self._pattern is None:
            return data
        if isinstance(data, dict):
            return {
                name: self.taken_out_of(value)
                for name, value in data.items()
                if not self.is_in(name)
            }
        if isinstance(data, list):
            return [self.taken_out_of(item) for item in data]
        if isinstance(data, (str, int, float)) and self.is_in(str(data)):
            return None
        return data
