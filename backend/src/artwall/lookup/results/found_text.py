"""Making what a source answers fit for an artwork. None of it can be trusted."""

from __future__ import annotations

import re
import unicodedata
from html.parser import HTMLParser

from artwall.catalog.saving.edit import FIRST_YEAR, LAST_YEAR
from artwall.lookup.sources.source import web_url

# More than any field takes, so that cleaning never has much to do.
MAX_RAW_LENGTH = 50_000
MAX_ADDRESS_LENGTH = 2_000

_PARAGRAPHS = frozenset(
    "p div ul ol blockquote h1 h2 h3 h4 h5 h6 title section article header footer main"
    " nav aside figure figcaption table dl".split()
)
_LINES = frozenset("br li tr td th dt dd option button label".split())
"""What stands apart on a page, so that its words do not run into those beside it."""
_WITHOUT_WORDS = {"script", "style", "template"}


class _Words(HTMLParser):
    """Collects the words between the tags, with entities decoded."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skipping: str | None = None

    def handle_starttag(self, tag: str, attrs: object) -> None:
        """Start a new line where the page would, and skip what is no text."""
        if tag in _WITHOUT_WORDS:
            self._skipping = self._skipping or tag
        self._break_at(tag)

    def handle_endtag(self, tag: str) -> None:
        """End what is skipped, and paragraphs."""
        if tag == self._skipping:
            self._skipping = None
        if tag in _PARAGRAPHS:
            self._break_at(tag)

    def handle_data(self, data: str) -> None:
        """Keep the words, with the line breaks that plain text may have."""
        if not self._skipping:
            self.parts.append(data)

    def _break_at(self, tag: str) -> None:
        if tag in _PARAGRAPHS:
            self.parts.append("\n\n")
        elif tag in _LINES:
            self.parts.append("\n")


def clean_text(raw: str, limit: int = MAX_RAW_LENGTH) -> str:
    """Return the words of a text, without markup or characters that do not show. Only
    as much of it is read as the limit says."""
    words = _Words()
    try:
        words.feed(raw[:limit])
        words.close()
    except AssertionError:
        # What some Python versions do with a broken declaration such as "<![".
        return ""
    text = "".join(
        " "
        if character != "\n" and unicodedata.category(character) in ("Cc", "Cs")
        else character
        for character in unicodedata.normalize("NFC", "".join(words.parts))
    )
    lines = "\n".join(" ".join(line.split()) for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", lines).strip()


def clean_line(raw: str) -> str:
    """Return the words of a text on a single line."""
    return " ".join(clean_text(raw).split())


def shortened(text: str, limit: int) -> str:
    """Return a text that fits its field, cut between words if it has to be."""
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    return (cut.rsplit(None, 1)[0] if " " in cut else cut).rstrip() + "…"


def parse_year(text: str) -> int | None:
    """Find the first year in a text such as "c. 1885" or "1503-1506"."""
    text = text.strip()
    if text.startswith("-") or re.search(r"\bb\.?\s?c\b", text, re.IGNORECASE):
        return None  # Before the first year that an artwork can have here.
    match = re.fullmatch(r"[0-9]{1,4}", text) or re.search(
        r"(?<![0-9])[0-9]{3,4}(?![0-9])", text
    )
    year = int(match.group()) if match else 0
    return year if FIRST_YEAR <= year <= LAST_YEAR else None


def web_address(text: str) -> str | None:
    """Return a complete http or https address, or nothing."""
    text = text.strip()
    url = web_url(text) if len(text) <= MAX_ADDRESS_LENGTH else None
    return str(url) if url else None
