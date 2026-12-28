"""What one task found and read on the web, for as long as it runs."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from artwall.artworks.words import has_word, words_of
from artwall.core.codes import told
from artwall.curator.exceptions import ToolProblemError
from artwall.curator.steps import Why, web_not_searched
from artwall.lookup.web.found import ReadPage, WebPage

MAX_PAGES_READ = 6


@dataclass(frozen=True)
class Lead:
    """A page or a picture that a search found. It is never a match by itself."""

    reference: str
    site: str
    title: str
    picture: str | None
    """The address of its picture that is closest to the user's work."""
    page: WebPage | None
    """None for a picture of which nothing tells on which page it is."""
    artwork_id: str | None
    """The work that its pictures were compared with."""
    words: str = ""
    """What was searched for."""


@dataclass(frozen=True)
class Named:
    """What the Curator said that a work is, with the words of a page."""

    title: str
    page: ReadPage
    """The page that says so."""
    proven: bool
    """Whether something else than that page told the title too, or its caption."""


@dataclass
class WebTask:
    """What a task knows of the web. One that has no tools for it leaves it empty."""

    offered: bool = False
    """Whether the task has the tools."""
    artist: str = ""
    """The artist of the work, when the task knows who that is."""
    words_with_artist: str = ""
    """The words that find the work by its artist and title, until a search had the name
    of the artist."""
    tried: bool = False
    """Whether it searched, or tried to."""
    searched: bool = False
    """Whether a search was answered."""
    searches: int = 0
    """How many searches it used, without the answers that Artwall still had."""
    silent: str = ""
    """The service, when it did not answer the latest search."""
    leads: dict[str, Lead] = field(default_factory=dict)
    """By their references."""
    read: dict[str, ReadPage] = field(default_factory=dict)
    """The pages that it read, by the address of the lead."""
    reading: set[str] = field(default_factory=set)
    """The addresses of those and of the ones that it reads now."""
    refused_by: dict[str, Why] = field(default_factory=dict)
    """The websites that did not let Artwall read, and what to tell about each."""
    named: dict[str, Named] = field(default_factory=dict)
    """The works that it named, by their references."""
    turns: dict[str, asyncio.Lock] = field(default_factory=dict)
    """For reading the pages of a website one after the other, by its name."""

    def note_words(self, words: str) -> None:
        """Note what it searches for. A part of the artist's name is enough."""
        searched_for = words_of(words)
        if any(has_word(searched_for, name) for name in words_of(self.artist)):
            self.words_with_artist = ""

    def take(self, per_work: int) -> None:
        """Take one of the searches for the work. Raises ToolProblemError."""
        if self.searches >= per_work:
            searches = "search" if per_work == 1 else f"{per_work} searches"
            spent = Why(
                told("work-searches-spent", searches=per_work),
                f"The {searches} for this work {'is' if per_work == 1 else 'are'}"
                " used up. Go on with what you found.",
            )
            raise ToolProblemError(web_not_searched, spent)
        self.searches += 1

    def give_back(self) -> None:
        """Take it off again, because it never reached the service."""
        self.searches -= 1

    def is_no_match(self, reference: str) -> bool:
        """Tell whether a reference stands for something that proves no title: a lead,
        or a work whose title had no proof when it was named."""
        named = self.named.get(reference)
        return reference in self.leads or (named is not None and not named.proven)
