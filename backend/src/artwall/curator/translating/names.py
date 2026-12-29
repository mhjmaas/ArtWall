"""The task that translates the names of artists, styles, tags, and collections, many at
once, and its tool."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import RunContext, Tool

from artwall.artworks.search_text import searchable
from artwall.artworks.words import words_of
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.catalog.translating.names import GivenName, LackingName
from artwall.core.codes import told
from artwall.curator.exceptions import NoArtworkError
from artwall.curator.steps import Step
from artwall.curator.task import Evidence, Task, TaskLimits
from artwall.curator.tools.answers import Answer, reported
from artwall.curator.translating.checking import tells_about_the_task
from artwall.curator.translating.goal import goal_for_names
from artwall.curator.workbench import Workbench
from artwall.curator.writing import called, told_language
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.quotation_marks import without_marks_around
from artwall.lookup.results.found_text import clean_line

LIMITS = TaskLimits(requests=6, seconds=300)
NAMES = "The names, as JSON:"
TRANSLATED = Step(told("names-translated"), "Translated names")
REFUSED = Step(told("translation-refused"), "Its translation could not be used")
_NOT_A_NAME = "Give the name alone, on one line."
_LONGER = "That name is longer than the one that is asked for. Do not complete names."
_WHICH_LANGUAGE = "Also tell which language the original is in."


class GivenEntry(BaseModel):
    """What the model calls one of them."""

    model_config = ConfigDict(extra="ignore")

    number: int = Field(description="The number of the original.")
    name: str
    original_language: str = Field(
        "", description="The language of the original, when that is not known."
    )


@dataclass
class Names:
    """The names of one task, and what is accepted for them."""

    language: str
    left: dict[int, LackingName] = field(default_factory=dict)
    """Those that the model got, by the numbers that it knows them by."""
    accepted: list[GivenName] = field(default_factory=list)

    def look_up(self, lacking: Sequence[LackingName]) -> None:
        """Take over the names that are lacking now, as the task starts, but those that
        were accepted before it had to start again."""
        done = {one.of.entry_id for one in self.accepted}
        left = [one for one in lacking if one.entry_id not in done]
        self.left = dict(enumerate(left, 1))

    def accept(self, given: Sequence[GivenEntry]) -> dict[int, str]:
        """Take over the names that are right, and return what is wrong with the
        others."""
        refused = {}
        for one in given:
            lacking = self.left.get(one.number)
            if lacking is None:
                continue
            name = without_marks_around(clean_line(one.name))
            language = told_language(one.original_language)
            if why := self._wrong_with(lacking, name, language):
                refused[one.number] = why
                continue
            self.accepted.append(GivenName(lacking, name, language))
            del self.left[one.number]
        return refused

    def _wrong_with(self, lacking: LackingName, name: str, language: str) -> str | None:
        most = MAX_LENGTHS["artist" if lacking.kind == "artist" else "tags"]
        if (
            not name
            or len(name) > most
            or tells_about_the_task(lacking.name, name, self.language)
        ):
            return _NOT_A_NAME
        # "Rembrandt" does not become "Rembrandt van Rijn" on the way.
        if lacking.kind == "artist" and words_of(name) > words_of(lacking.name):
            return _LONGER
        is_same = searchable(name) == searchable(lacking.name)
        if lacking.language == NOT_KNOWN == language and not is_same:
            return _WHICH_LANGUAGE
        return None


def names_task(
    names: Names,
    look_up: Callable[[], Sequence[LackingName]],
    *,
    about_work: str | None = None,
) -> Task:
    """Return the task for the names that are lacking. They are looked up each time that
    it starts, so that what is hidden meanwhile is told no more. When they are those of
    one work, by its Artwork ID, nothing is asked once that is no art any more."""

    async def gather(workbench: Workbench) -> Evidence:
        if about_work is not None:
            find = workbench.library.catalog.curators_art.find
            known = await run_in_threadpool(find, about_work)
            if known is None:
                raise NoArtworkError(about_work)
            workbench.tells_of([known], with_notes=False)
        names.look_up(await run_in_threadpool(look_up))
        workbench.tells_of_entries(one.entry_id for one in names.left.values())
        if not names.left:
            workbench.is_over = True
        told_names = [
            {
                name: value
                for name, value in {
                    "number": number,
                    "kind": one.kind,
                    "name": one.name,
                    "language": "not known"
                    if one.language == NOT_KNOWN
                    else called(one.language),
                    "about": one.about,
                }.items()
                if value
            }
            for number, one in names.left.items()
        ]
        return Evidence(f"{NAMES}\n{json.dumps(told_names, ensure_ascii=False)}")

    async def save_names(
        ctx: RunContext[Workbench], names_given: list[GivenEntry]
    ) -> Answer:
        """Save what the names are in the language that is asked for, each by its
        number. When one is refused, only that one has to come again."""
        before = len(names.left)
        refused = await run_in_threadpool(names.accept, names_given)
        # Nothing more can come of it, so the model is not asked again.
        ctx.deps.is_over = not names.left
        answer = {
            "refused": {str(number): why for number, why in refused.items()},
            "still_to_save": [*names.left],
        }
        step = TRANSLATED if len(names.left) < before else REFUSED
        return Answer({name: one for name, one in answer.items() if one}, (step,))

    return Task(
        name="Translating names",
        goal=goal_for_names(names.language),
        request=f"Translate the names into {called(names.language)}.",
        tools=(),
        extra=(Tool(reported(save_names)),),
        limits=LIMITS,
        language=names.language,
        gather=gather,
        artwork_id=about_work,
    )
