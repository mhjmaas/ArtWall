"""What a search of the web finds, whichever service searched, and what a page says."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WebPicture:
    """A picture that a search found, or that is on a page."""

    address: str
    caption: str = ""
    """What is said about it. A service can have written that itself."""
    on_page: bool = False
    """Whether the page itself has the caption, so that it can prove something."""


@dataclass(frozen=True)
class WebPage:
    """A page that a search found."""

    address: str
    title: str
    snippet: str = ""
    text: str | None = None
    """The words of the page, when the service has them."""
    pictures: tuple[WebPicture, ...] = ()


@dataclass(frozen=True)
class Found:
    """What one search found."""

    pages: tuple[WebPage, ...] = ()
    pictures: tuple[WebPicture, ...] = ()
    """Those of which the service does not tell on which page they are."""


@dataclass(frozen=True)
class ReadPage:
    """A page that was read."""

    address: str
    title: str
    text: str
    pictures: tuple[WebPicture, ...] = ()
