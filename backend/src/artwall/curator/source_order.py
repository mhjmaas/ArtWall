"""The order in which a task asks the sources: WikiArt after the others, and Wikipedia
and the web after those, in either order. A tool that is asked for too early refuses."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Literal, get_args

from artwall.artworks.search_text import name_key
from artwall.core.codes import told
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import Step
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.sources.source import Source

Where = Literal["sources", "wikiart", "wikipedia"]
"""Where a tool looks. The sources are those other than WikiArt and Wikipedia."""
Place = Where | Literal["web"]

COMES_AFTER: Mapping[Place, tuple[Where, ...]] = {
    "sources": (),
    "wikiart": ("sources",),
    "wikipedia": ("sources", "wikiart"),
    "web": ("sources", "wikiart"),
}
# What users hear when the model asks for one too early.
TOO_EARLY: Mapping[Place, Step] = {
    "wikiart": Step(
        told("wikiart-too-early"),
        "Wanted to ask WikiArt, which comes after the other sources",
    ),
    "wikipedia": Step(
        told("wikipedia-too-early"),
        "Wanted to ask Wikipedia, which comes after the other sources",
    ),
    "web": Step(
        told("web-too-early"),
        "Wanted to search the web, which comes after the sources",
    ),
}
# What the model hears then.
SEARCH_FIRST = "Use search_sources first."
SEARCH_THERE_FIRST = "Use search_sources with “{where}” as where first."
LIST_FIRST = "Use list_artist_works with “{where}” as where first."


@dataclass(frozen=True)
class SwitchedOn:
    """The sources that are on, by when they are asked."""

    first: list[Source]
    """Those that are searched first, in the user's order."""
    wikiart: Source | None = None
    wikipedia: Source | None = None

    @property
    def by_where(self) -> dict[Where, list[Source]]:
        """The sources by where a tool looks, in the order in which they are asked,
        without those that are off."""
        each: dict[Where, list[Source]] = {
            "sources": self.first,
            "wikiart": [self.wikiart] if self.wikiart else [],
            "wikipedia": [self.wikipedia] if self.wikipedia else [],
        }
        return {where: sources for where, sources in each.items() if sources}

    @property
    def by_id(self) -> dict[str, Source]:
        """All of them, by their IDs."""
        return {one.id: one for sources in self.by_where.values() for one in sources}

    def choices(self, among: Collection[Where] = get_args(Where)) -> list[Where]:
        """Return where a model can choose to look, among what a tool can do. Nothing
        when that is only the sources, so that it hears of no others."""
        on = [where for where in self.by_where if where in among]
        return [] if on == ["sources"] else on


@dataclass
class SourceOrder:
    """What a task asked each source so far, which decides what it may ask next.

    What asks a source notes that once it is done, because a model can ask for the next
    in the same turn. It does so for each source by itself, so that asking one again
    never makes the others count as asked. One that did not answer counts too."""

    _searched: set[tuple[str, str]] = field(default_factory=set)
    """The sources, by ID, with the words that they were searched for, by key."""
    _listed: set[tuple[str, str]] = field(default_factory=set)
    """The sources with the artists, by key, whose works they were asked for."""

    def note_searched(self, source: Source, words: str) -> None:
        """Note that a source was searched for some words."""
        self._searched.add((source.id, name_key(words)))

    def note_listed(self, source: Source, artist: str) -> None:
        """Note that a source was asked for the works of an artist."""
        self._listed.add((source.id, artist_key(artist)))

    def was_searched_for(self, source: Source, words: str) -> bool:
        """Tell whether a source was searched for these words, in any case."""
        return (source.id, name_key(words)) in self._searched

    def not_searched(self, in_use: SwitchedOn) -> list[Where]:
        """Return which of those that are on were not searched yet, for any words."""
        return [
            where
            for where in in_use.by_where
            if self._is_left(where, in_use, artist=None)
        ]

    def check(
        self, place: Place, in_use: SwitchedOn, *, artist: str | None = None
    ) -> None:
        """Refuse to ask a place before those that come first were: searched, or for an
        artist, asked for the works of that artist."""
        for where in COMES_AFTER[place]:
            if not self._is_left(where, in_use, artist):
                continue
            first = SEARCH_THERE_FIRST if in_use.choices() else SEARCH_FIRST
            if artist is not None:
                first = LIST_FIRST
            raise RefusedError(TOO_EARLY[place], first.format(where=where))

    def _is_left(self, where: Where, in_use: SwitchedOn, artist: str | None) -> bool:
        """Tell whether one of the sources there was not asked yet."""
        sources = in_use.by_where.get(where, [])
        if artist is not None:
            key = artist_key(artist)
            return any((source.id, key) not in self._listed for source in sources)
        searched = {source_id for source_id, _ in self._searched}
        return any(source.id not in searched for source in sources)
