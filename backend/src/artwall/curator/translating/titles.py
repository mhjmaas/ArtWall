"""The title of a work that is translated, by the rules of a match: first what the
sources have in the language, and only then what the Curator makes of it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.file_titles import titles_of_file
from artwall.artworks.origins import FILE, is_a_source
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import text_to_translate
from artwall.artworks.words import versions_in, words_of
from artwall.artworks.work_texts import texts_of
from artwall.catalog.translating.saving import match_origins
from artwall.curator.curating.matching.overruled import overruled
from artwall.curator.curating.naming.titles import GivenTitle, settled_title
from artwall.curator.curating.search_words import searches_for
from artwall.curator.tools.compared import Users, users_work
from artwall.curator.tools.searching import answer_of, ask_each
from artwall.curator.translating.fetching import OnceMore
from artwall.curator.translating.settling import match_from, results_on_page
from artwall.curator.unanswered import SECONDS_FOR_ANSWER
from artwall.curator.workbench import Workbench
from artwall.lookup.results.recent import FoundResult
from artwall.lookup.sources.languages import languages_of
from artwall.lookup.sources.source import Source
from artwall.lookup.sources.store import UnreadableSourcesError


@dataclass(frozen=True)
class FoundTitle:
    """What the sources have for the title of a work."""

    results: tuple[FoundResult, ...] = ()
    """The results that are the same work, its match first."""
    silent: str | None = None
    """The name of a source that did not answer."""


@dataclass
class TitleSearch:
    """Looks for the title of one work, when it has its turn."""

    workbench: Workbench
    known: ArtworkRecord
    """The work as the Curator may know it."""
    asked: OnceMore
    """What is on the page of its match."""

    async def find(self) -> FoundTitle:
        """Search the sources for the work, unless its match tells the title, or that
        would be looking for a match again. A source that does not answer is asked
        twice."""
        results = _of_match(self.known, self.asked)
        if self.asked.silent is not None or self._has_title(results):
            return FoundTitle(results, self.asked.silent)
        try:
            sources = await run_in_threadpool(self.workbench.in_use)
        except UnreadableSourcesError:
            return FoundTitle(results, silent="")
        if self.known.curation_status == "unable-to-match":
            return FoundTitle(results)
        users = await users_work(self.workbench, None)
        with_titles = [
            source
            for source in sources.first
            if (told := languages_of(source)) is None or self.workbench.language in told
        ]
        if users is None or not with_titles:
            return FoundTitle(results)
        for words in searches_for(self.known):
            silent = await self._search(with_titles, words, users)
            if silent is not None:
                return FoundTitle(results, silent)
            found = overruled(self.workbench, self.known)
            same = tuple(one for one in found if _is_same_version(self.known, one))
            if found:
                # The other words are for when these find nothing.
                return FoundTitle((*results, *same))
        return FoundTitle(results)

    async def _search(
        self, sources: list[Source], words: str, users: Users
    ) -> str | None:
        """Search the sources, and return the name of one that did not answer, also when
        it was asked again."""
        workbench = self.workbench
        for _ in range(2):
            asked = await ask_each(workbench, sources, words, users, SECONDS_FOR_ANSWER)
            answer = answer_of(workbench, asked, words)
            for step in answer.steps:
                workbench.report(step)
            sources = [one.source for one in asked if one.error and one.error.temporary]
            if not sources:
                return None
        return sources[0].name

    def _has_title(self, results: Sequence[FoundResult]) -> bool:
        settled = settled_title(
            self.known,
            results,
            GivenTitle(),
            self.workbench.language,
            again=False,
        )
        return not settled.lacks_title


def title_is_missing(
    known: ArtworkRecord, stored: ArtworkRecord, language: str
) -> bool:
    """Tell whether a work lacks its title in a language, and the Curator may hear of
    the one that it goes by."""
    original = text_to_translate(texts_of(known, "title"), language)
    if original is None:
        return False
    # The user sees the title of a file that is hidden from the Curator.
    is_hidden = titles_of_file(known) != titles_of_file(stored)
    return not (is_hidden and original[1].origin == FILE)


def _of_match(known: ArtworkRecord, asked: OnceMore) -> tuple[FoundResult, ...]:
    """Return the match of a work with what is on its page. One whose page tells nothing
    is there too, or nobody would know that its title is that of another result."""
    found: list[FoundResult] = []
    for link, origin in match_origins(known).items():
        if link in asked.on_pages:
            found += results_on_page(known, link, *asked.on_pages[link])
        elif is_a_source(origin):
            found.append(match_from(origin))
    return tuple(found)


def _is_same_version(known: ArtworkRecord, found: FoundResult) -> bool:
    """Tell whether a result is no study or copy, unless the work is one."""
    result = found.result
    artists = words_of(f"{known.artist} {result.artist}")
    ours = [one.text for one in texts_of(known, "title").values() if not one.outdated]
    return _versions(ours, artists) == _versions([*result.every_title], artists)


def _versions(titles: Sequence[str], artists: set[str]) -> set[str]:
    return {one for title in titles for one in versions_in(title, artists)}
