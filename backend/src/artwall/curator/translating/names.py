"""The task that translates the names of artists, styles, tags, and collections, many at
once, and its tool."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import RunContext, Tool

from artwall.artworks.search_text import searchable
from artwall.artworks.words import words_of
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.catalog.translating.names.named import (
    EntryKey,
    GivenName,
    LackingName,
    ListedKey,
    Original,
)
from artwall.catalog.translating.names.proposed import keys_of
from artwall.core.codes import told
from artwall.curator.exceptions import NoArtworkError
from artwall.curator.steps import Step
from artwall.curator.task import Evidence, Task, TaskLimits
from artwall.curator.tools.answers import Answer, reported
from artwall.curator.translating.checking import checked, tells_about_the_task
from artwall.curator.translating.goal import goal_for_names
from artwall.curator.workbench import Workbench
from artwall.curator.writing import called, told_language
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.quotation_marks import without_marks_around
from artwall.lookup.results.found_text import clean_line

LIMITS = TaskLimits(requests=6, seconds=300)
LIMITS_WITH_TEXTS = TaskLimits(requests=8, seconds=600)
NAMES = "The names, as JSON:"
TRANSLATED = Step(told("names-translated"), "Translated names")
REFUSED = Step(told("translation-refused"), "Its translation could not be used")
_NOT_A_NAME = "Give the name alone, on one line."
_LONGER = "That name is longer than the one that is asked for. Do not complete names."
_NOT_ALL = "Something of it is missing."
_WHICH_LANGUAGE = "Also tell which language the original is in."


class GivenEntry(BaseModel):
    """What the model calls one of them."""

    model_config = ConfigDict(extra="ignore")

    number: int = Field(description="The number of the original.")
    name: str
    original_language: str = Field(
        "", description="The language of the original, when that is not known."
    )


class GivenTexts(BaseModel):
    """What the model calls one of them, and says about it."""

    model_config = ConfigDict(extra="ignore")

    number: int = Field(description="The number of the original.")
    name: str = ""
    original_language: str = Field(
        "", description="The language of the original, when that is not known."
    )
    sentence: str = ""
    reason: str = ""


@dataclass
class Names:
    """The names of one task, and what is accepted for them."""

    language: str
    left: dict[int, LackingName] = field(default_factory=dict)
    """Those that the model got, by the numbers that it knows them by, with what is
    still missing of each."""
    given: dict[EntryKey, GivenName] = field(default_factory=dict)

    @property
    def accepted(self) -> list[GivenName]:
        """What is accepted, each name with the texts that go with it."""
        return list(self.given.values())

    def look_up(self, lacking: Sequence[LackingName]) -> None:
        """Take over the names that are lacking now, as the task starts, but what was
        accepted before it had to start again."""
        left = (_without(one, self.given.get(one.key)) for one in lacking)
        self.left = dict(enumerate((one for one in left if not one.is_done), 1))

    def accept(self, given: Sequence[GivenEntry | GivenTexts]) -> dict[int, str]:
        """Take over what is right, each text by itself, and return what is wrong with
        the others."""
        refused = {}
        for one in given:
            lacking = self.left.get(one.number)
            if lacking is None:
                continue
            why = []
            if lacking.lacks_name:
                why.append(self._accept_name(lacking, one))
            if isinstance(one, GivenTexts):
                why += self._accept_texts(lacking, one)
            left = _without(lacking, self.given.get(lacking.key))
            if left.is_done:
                del self.left[one.number]
            else:
                self.left[one.number] = left
                refused[one.number] = " ".join(filter(None, why)) or _NOT_ALL
        return refused

    def _accept_name(
        self, lacking: LackingName, one: GivenEntry | GivenTexts
    ) -> str | None:
        name = without_marks_around(clean_line(one.name))
        language = told_language(one.original_language)
        if why := self._wrong_with(lacking, name, language):
            return why
        self._keep(lacking, name=name, language_told=language)
        return None

    def _accept_texts(self, lacking: LackingName, one: GivenTexts) -> list[str]:
        why = []
        for part, original, given in (
            ("sentence", lacking.sentence, one.sentence),
            ("reason", lacking.reason, one.reason),
        ):
            if original is None:
                continue
            found = checked(original.text, given, original.language, self.language)
            if found.refusal is None:
                self._keep(lacking, **{part: found.text})
            else:
                why.append(f"The {part}: {found.refusal.why}")
        return why

    def _keep(self, lacking: LackingName, **given: str) -> None:
        # Of the texts as they were asked for first, which the catalog compares.
        before = self.given.get(lacking.key) or GivenName(lacking)
        self.given[lacking.key] = replace(before, **given)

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


def _without(lacking: LackingName, given: GivenName | None) -> LackingName:
    """Return what is still missing of a name after something was accepted."""
    if given is None:
        return lacking
    return replace(
        lacking,
        lacks_name=lacking.lacks_name and given.name is None,
        sentence=None if given.sentence else lacking.sentence,
        reason=None if given.reason else lacking.reason,
    )


def names_task(
    names: Names,
    look_up: Callable[[], Sequence[LackingName]],
    *,
    about_work: str | None = None,
    with_texts: bool = False,
) -> Task:
    """Return the task for the names that are lacking. They are looked up each time that
    it starts, so that what is hidden meanwhile is told no more. When they are those of
    one work, by its Artwork ID, nothing is asked once that is no art any more. With
    texts, those can lack a sentence and a reason too."""

    async def gather(workbench: Workbench) -> Evidence:
        if about_work is not None:
            find = workbench.library.catalog.curators_art.find
            known = await run_in_threadpool(find, about_work)
            if known is None:
                raise NoArtworkError(about_work)
            workbench.tells_of([known], with_notes=False)
        names.look_up(await run_in_threadpool(look_up))
        left = names.left.values()
        workbench.tells_of_entries(
            one.key.entry_id for one in left if isinstance(one.key, ListedKey)
        )
        workbench.tells_of_proposed(keys_of(left))
        if not names.left:
            workbench.is_over = True
        told_names = [
            {
                name: value
                for name, value in {"number": number, **_told_about(one)}.items()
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
        return await save(ctx.deps, names_given)

    async def save_names_and_texts(
        ctx: RunContext[Workbench], names_given: list[GivenTexts]
    ) -> Answer:
        """Save the names, and the sentences and reasons where they are asked for, each
        by its number. When something is refused, only that has to come again."""
        return await save(ctx.deps, names_given)

    async def save(
        workbench: Workbench, given: Sequence[GivenEntry | GivenTexts]
    ) -> Answer:
        before = len(names.accepted)
        # A long text takes a moment, in which the rest of Artwall goes on.
        refused = await run_in_threadpool(names.accept, given)
        # Nothing more can come of it, so the model is not asked again.
        workbench.is_over = not names.left
        answer = {
            "refused": {str(number): why for number, why in refused.items()},
            "still_to_save": [*names.left],
        }
        step = TRANSLATED if len(names.accepted) > before else REFUSED
        return Answer({name: one for name, one in answer.items() if one}, (step,))

    tool = save_names_and_texts if with_texts else save_names
    return Task(
        name="Translating names",
        goal=goal_for_names(names.language, with_texts=with_texts),
        request=f"Translate the names into {called(names.language)}.",
        tools=(),
        extra=(Tool(reported(tool)),),
        limits=LIMITS_WITH_TEXTS if with_texts else LIMITS,
        language=names.language,
        gather=gather,
        artwork_id=about_work,
    )


def _told_about(one: LackingName) -> dict[str, str]:
    """Return what the model hears of a name, with an empty text for the rest."""

    def language(original: Original) -> str:
        known = original.language != NOT_KNOWN
        return called(original.language) if known else "not known"

    texts = {
        "sentence": one.sentence,
        "reason": one.reason,
    }
    return {
        "kind": one.kind,
        "name" if one.lacks_name else "called": one.name,
        "language": language(Original(one.name, one.language))
        if one.lacks_name
        else "",
        "about": one.about,
        **{part: text.text if text else "" for part, text in texts.items()},
    }
