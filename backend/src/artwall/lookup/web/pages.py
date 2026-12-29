"""Reading a page of the web: its words, and its pictures with what it says about
them."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin

from artwall.lookup.results.found_text import clean_text
from artwall.lookup.web.found import ReadPage, WebPicture
from artwall.lookup.web.reading_answers import (
    MAX_CAPTION,
    MAX_TITLE,
    address,
    line,
    shown,
)

MAX_HTML = 1_000_000
"""How many characters of a page are read. Some are mostly programs."""
MAX_PICTURES = 200
_PICTURE_IN = ("data-src", "data-lazy-src", "data-original", "src")
"""Where the address of a picture is. A page that loads them late has only a
placeholder in the last."""
_CHARSET = re.compile(rb"<meta[^>]{0,200}?charset\s*=\s*[\"']?([\w-]{2,40})", re.I)


class _Pictures(HTMLParser):
    """Collects the title of a page, and its pictures with their captions."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.base = ""
        self.pictures: list[tuple[str, list[str]]] = []
        """The addresses as the page has them, with the texts about each."""
        self._in_title = False
        self._in_caption = False
        self._figure: int | None = None
        """Where the pictures of the figure start."""
        self._caption = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Note a picture, or where a text that counts starts."""
        given = {name: value or "" for name, value in attrs}
        if tag == "title" and not self.title:
            self._in_title = True
        elif tag == "base" and not self.base:
            self.base = given.get("href", "")
        elif tag == "figure":
            self._figure, self._caption = len(self.pictures), ""
        elif tag == "figcaption":
            self._in_caption = True
        elif tag == "img" and len(self.pictures) < MAX_PICTURES:
            found = next(filter(None, (given.get(one) for one in _PICTURE_IN)), "")
            if found and not found.startswith("data:"):
                texts = [given.get("alt", ""), given.get("title", "")]
                self.pictures.append((found, texts))

    def handle_endtag(self, tag: str) -> None:
        """End a text, and give the caption of a figure to its pictures."""
        if tag == "title":
            self._in_title = False
        elif tag == "figcaption":
            self._in_caption = False
        elif tag == "figure" and self._figure is not None:
            for _, texts in self.pictures[self._figure :]:
                texts.insert(0, self._caption)
            self._figure, self._in_caption = None, False

    def handle_data(self, data: str) -> None:
        """Keep the words of a title or a caption."""
        if self._in_title:
            self.title += data
        elif self._in_caption:
            self._caption += data


def read_html(html: str, page: str) -> ReadPage:
    """Return what a page says, given with the address that it is at."""
    html = html[:MAX_HTML]
    found = _Pictures()
    try:
        found.feed(html)
        found.close()
    except AssertionError:
        pass  # A broken declaration, for some Python versions. The rest stays.
    base = urljoin(page, found.base)
    pictures: dict[str, WebPicture] = {}
    for at, texts in found.pictures:
        where = address(_joined(base, at))
        if where is None:
            continue
        own = dict.fromkeys(filter(None, (line(one, MAX_CAPTION) for one in texts)))
        picture = WebPicture(where, " · ".join(own), on_page=bool(own))
        if where not in pictures or not pictures[where].caption:
            pictures[where] = picture
    return ReadPage(
        address=page,
        title=line(found.title, MAX_TITLE),
        text=shown(clean_text(html, MAX_HTML)),
        pictures=tuple(pictures.values()),
    )


def _joined(base: str, at: str) -> str:
    try:
        return urljoin(base, at.strip())
    except ValueError:
        return ""  # Such as a broken IPv6 address.


def decoded(content: bytes, media_type: str) -> str:
    """Return the text of a page, in the encoding that it says it has."""
    named = re.search(r"charset\s*=\s*[\"']?([\w-]+)", media_type, re.I)
    meta = _CHARSET.search(content[:4_096])
    name = named[1] if named else meta[1].decode("ascii") if meta else "utf-8"
    try:
        return content.decode(name, errors="replace")
    except LookupError:
        return content.decode("utf-8", errors="replace")
