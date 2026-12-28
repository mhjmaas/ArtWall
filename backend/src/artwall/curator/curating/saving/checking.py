"""What Artwall makes of the details that the Curator gives, by the rules of curating.

What it can settle, it leaves out or changes, tells so, and keeps the rest. It refuses
only what it cannot decide for the Curator.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from artwall.artworks.origins import Origin, OriginField
from artwall.artworks.record import ArtworkRecord, Candidate
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.store import Lists
from artwall.catalog.saving.choices import Choices
from artwall.catalog.saving.curation import CURATOR, Curation, Suggested, Value
from artwall.catalog.saving.what_stays import Curated
from artwall.curator.curating.choosing import (
    MAX_NAME,
    style_origin,
    suggested,
    the_style,
    usable,
)
from artwall.curator.curating.matching.match import Match, match_of
from artwall.curator.curating.matching.results import candidate, considered_in
from artwall.curator.curating.naming.settling import Called, settle_names
from artwall.curator.curating.saving.artist_names import WhichArtist, which_artist
from artwall.curator.curating.saving.description import described
from artwall.curator.curating.saving.given import MAX_NOTES, MOST_CONSIDERED, Given
from artwall.curator.curating.staying import (
    about_removed,
    about_those_that_stay,
    may_change,
)
from artwall.curator.curating.texts import MAX_ACCEPTED, fitted, listed, plain
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED
from artwall.curator.tools.lists import PLURALS
from artwall.curator.tools.references import reference_in
from artwall.curator.workbench import Workbench
from artwall.curator.writing import as_written
from artwall.lookup.results.found_text import shortened

TOO_LONG = (
    f"One of your texts is much too long. Each has at most {MAX_ACCEPTED:,} characters."
    " Say it briefly, and save the details again."
)
NO_NOTES = "Write notes for the user."
NO_RESULT = (
    "Give the reference of the result that is the same work as result. Without one, say"
    " “no clear match”."
)
NO_SUCH_INPUT = "save_details has no input {names}, so Artwall left that out."
MOST_NAMES = 20
MOST_NEW = 5


@dataclass(frozen=True)
class Work:
    """The work that is saved, and what its task may do."""

    known: ArtworkRecord
    """As the Curator may know it."""
    stored: ArtworkRecord
    """As it is stored. What the user has decides what stays, also what the Curator may
    not know."""
    choices: Choices
    lists: Lists

    @property
    def is_looked_up(self) -> bool:
        """Whether the Curator is to look for its details in the sources."""
        return "details" in self.choices.parts


@dataclass(frozen=True)
class Checked:
    """What of the details can be saved."""

    curation: Curation
    """Without what Artwall tells below the notes."""
    match: Match | None
    artist: WhichArtist
    called: Called = field(default_factory=Called)
    """What the work and its artist are called in the language of the task."""
    changes: list[str] = field(default_factory=list)
    """What Artwall left out, changed, or added, for the Curator."""


async def match_in(workbench: Workbench, work: Work, given: Given) -> Match | None:
    """Return the match, or None when the Curator found none. Refuses one that is not
    accepted, and notes that cannot be used."""
    texts = (given.notes, given.why_no_style, given.why_not_the_same)
    if any(text and len(text) > MAX_ACCEPTED for text in texts):
        raise RefusedError(NOT_ACCEPTED, TOO_LONG)
    if not plain(given.notes):
        raise RefusedError(NOT_ACCEPTED, NO_NOTES)
    if not given.is_match:
        return None
    if not given.result:
        raise RefusedError(NOT_ACCEPTED, NO_RESULT)
    return await match_of(
        workbench, work.known, work.stored, given.result, work.choices
    )


async def checked(
    workbench: Workbench, work: Work, given: Given, match: Match | None
) -> Checked:
    """Return what can be saved of the details, or refuse them."""
    return await _Checking(workbench, work, given, match).result()


@dataclass
class _Checking:
    """Checking the details of one save."""

    workbench: Workbench
    work: Work
    given: Given
    match: Match | None
    changes: list[str] = field(default_factory=list)

    async def result(self) -> Checked:
        """Return what can be saved, with what was changed, in the order of the
        details."""
        work, given, match = self.work, self.given, self.match
        status: Curated = "curated" if match else "unable-to-match"
        changing = may_change(work.stored, work.choices, status)
        if unknown := given.unknown_inputs[:MOST_NEW]:
            names = [f"“{shortened(plain(name), MAX_NAME)}”" for name in unknown]
            self._tell(NO_SUCH_INPUT.format(names=listed(names)))
        if match:
            self._tell(match.year_from)
        fields = {**match.fields} if match else {}
        if given.description and "description" in changing:
            fields["description"] = self._description()
        if given.style and "style" in changing:
            fields["style"] = self._style(given.style)
        artist = await which_artist(
            self.workbench, work.stored, match, work.choices, given.artist_as
        )
        if artist.chosen:
            fields["artist"] = (artist.chosen, fields["artist"][1])

        tags = self._names("tag", given.tags)
        collections = self._names("collection", given.collections)
        curation = Curation(
            status=status,
            notes=fitted(
                as_written(plain(given.notes), self.workbench.language), MAX_NOTES
            ),
            fields=fields,
            tags=dict.fromkeys(tags, CURATOR),
            collections=dict.fromkeys(collections, CURATOR),
            suggestions=self._new_entries(),
            titles=match.titles if match else {},
            artist=match.artist if match else None,
            match=candidate(match.found) if match else None,
            match_not_confirmed=bool(match and match.not_confirmed),
            candidates=() if match else self._considered(),
            language=self.workbench.language,
        )
        self._tell_what_stays({*fields}, tags, collections, changing)
        called = await settle_names(
            self.workbench,
            work.known,
            work.stored,
            work.choices,
            given,
            match,
            curation,
        )
        curation = replace(curation, settled=called.settled)
        return Checked(curation, match, artist, called, self.changes)

    def _tell(self, *changes: str) -> None:
        """Keep what Artwall changed, if anything, for the Curator."""
        self.changes += filter(None, changes)

    def _first(self, names: list[str] | None, what: str, most: int) -> list[str]:
        """Return as many of the names as Artwall reads at most, because a model can
        repeat itself."""
        if names and len(names) > most:
            self._tell(f"Artwall read only the first {most} of your {what}.")
        return (names or [])[:most]

    def _description(self) -> tuple[Value, Origin]:
        text, origin, cut = described(self.workbench, self.given, self.match)
        self._tell(cut)
        return as_written(text, self.workbench.language), origin

    def _style(self, given: str) -> tuple[Value, Origin]:
        """Return the style with its origin, or refuse one that is not in the lists."""
        style = the_style(self.work.lists, given)
        named = reference_in(self.workbench, self.given.style_from or "")
        # A text about the match stands for it.
        named = self.workbench.articles.get(named, named)
        found = self.match.found if self.match else None
        origin, own = style_origin(style, named, found)
        self._tell(own)
        return style, origin

    def _names(self, list_name: ListName, given: list[str] | None) -> tuple[str, ...]:
        """Return the tags or the collections."""
        first = self._first(given, PLURALS[list_name], MOST_NAMES)
        names, left_out = usable(self.work.lists, list_name, first)
        self._tell(*left_out)
        return names

    def _new_entries(self) -> tuple[Suggested, ...]:
        """Return the new entries for the lists."""
        new: list[Suggested] = []
        for list_name, given in self.given.new_entries.items():
            first = self._first(given, f"new {PLURALS[list_name]}", MOST_NEW)
            entries, left_out = suggested(
                self.work.lists, list_name, first, self.workbench.language
            )
            new += entries
            self._tell(*left_out)
        return tuple(new)

    def _considered(self) -> tuple[Candidate, ...]:
        """Return the results that are another work."""
        first = self._first(
            self.given.considered, "considered results", MOST_CONSIDERED
        )
        results, left_out = considered_in(self.workbench, first)
        self._tell(left_out)
        return results

    def _tell_what_stays(
        self,
        fields: set[OriginField],
        tags: tuple[str, ...],
        collections: tuple[str, ...],
        changing: list[str],
    ) -> None:
        """Tell which of the details are not saved, because the work keeps its own."""
        # A style and description that stay are not among the fields.
        has = {
            "description": self.given.description,
            "style": self.given.style,
            "tags": tags,
            "collections": collections,
        }
        names = {*fields, *(name for name, value in has.items() if value)}
        stored = self.work.stored
        self._tell(
            *about_those_that_stay(names, changing),
            *about_removed(tags, stored.removed_tags),
            *about_removed(collections, stored.removed_collections),
        )
