"""The tool with which the Curator saves the details of its artwork. It keeps the
rules of curating, so that no answer of the model gets around them.

It only puts them together: checking.py has what is accepted, asking_again.py and
questions.py what comes before a save is kept, and notes.py what Artwall tells the user
below the notes.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.catalog.saving.choices import EVERYTHING, Choices
from artwall.catalog.saving.curation import Curation
from artwall.core.codes import told
from artwall.curator.curating.matching.match import Match
from artwall.curator.curating.saving.asking_again import (
    AskedAgain,
    answered_since,
    ask_again,
)
from artwall.curator.curating.saving.checking import Checked, checked, match_in
from artwall.curator.curating.saving.corrected import corrected
from artwall.curator.curating.saving.given import Given
from artwall.curator.curating.saving.notes import artwalls_notes
from artwall.curator.curating.saving.questions import Questions, Unsettled, unsettled
from artwall.curator.curating.task_work import Work
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED, details_saved, waits_for_wikiart
from artwall.curator.tools.answers import Answer, refusal
from artwall.curator.workbench import Workbench
from artwall.lookup.exceptions import SourceSpentError

NO_WORK = "This work is no longer among the user's art, so there is nothing to save."
KEPT = "Kept. The details are saved once you are done."
CHECK_YOUR_NOTES = (
    "Artwall did what “changed” tells. Only when your notes say something else, save"
    " the details again with everything else the same, and notes that are right."
)


@dataclass(frozen=True)
class ToCorrect:
    """A save that is kept, of which only texts are to come again in another language,
    or names that it lacked."""

    given: Given
    match: Match | None
    with_choices: bool
    """Whether the Curator was asked for more than those at the same time."""


@dataclass
class Saved:
    """What the tool accepted for the work of its task, saved once that ends, and what it
    keeps between two saves."""

    curation: Curation | None = None
    questions: Questions = field(default_factory=Questions)
    to_correct: ToCorrect | None = None
    in_another_language: int = 0
    """How many texts of what is kept are still in another language, for a report."""
    late: dict[str, object] = field(default_factory=dict)
    """What the source of a match told only while saving. It does not tell that again,
    so the next answer has it, whatever that is."""

    def forget(self) -> None:
        """Forget all of it, because the task starts again."""
        self.curation, self.questions, self.late = None, Questions(), {}
        self.to_correct, self.in_another_language = None, 0

    def needs_wikiart(self, is_looked_up: bool) -> bool:
        """Tell whether a work needs WikiArt after a task that could not ask it: it was
        looked up, without a match that Artwall confirmed."""
        found = self.curation
        is_confirmed = (
            found is not None
            and found.status == "curated"
            and not found.match_not_confirmed
        )
        return is_looked_up and not is_confirmed


@dataclass
class _Saving:
    """Saving the work of one task, which the model can do more than once."""

    artwork_id: str
    saved: Saved
    choices: Choices

    async def save(self, ctx: RunContext[Workbench], given: Given) -> Answer:
        """Keep the details, or tell what is wrong with them or has to come first."""
        try:
            answer = await self._save(ctx, given)
        except RefusedError as refused:
            answer = refusal(refused)
        except SourceSpentError:
            # The match is WikiArt's, which has to tell the rest of it.
            self.saved.curation = None
            ctx.deps.is_over = True
            raise
        late, self.saved.late = self.saved.late, {}
        assert isinstance(answer.value, dict)  # Every answer here is one.
        return replace(answer, value={**answer.value, **late})

    async def _save(self, ctx: RunContext[Workbench], given: Given) -> Answer:
        """Keep the details, or tell what has to come first. Raises RefusedError."""
        workbench = ctx.deps
        work = await self._work(workbench)
        workbench.doing(told("saving-details"))
        if self.saved.to_correct:
            return await self._correct(workbench, work, given, self.saved.to_correct)
        match = await match_in(workbench, work, given)
        if match:
            self.saved.late = match.late
        details = await checked(workbench, work, given, match)
        gives_up = work.is_looked_up and match is None
        # By the ID that it has now, by which the requests were noted: a scan can have
        # given it another one since its task was made.
        again = await ask_again(ctx, work.known.id) if gives_up else AskedAgain()
        about = await unsettled(workbench, work, given, details)
        changes = [*details.changes, *again.changes]
        changed: dict[str, object] = {"changed": changes} if changes else {}
        new = answered_since(again)
        # Near its end a task keeps what it gets, because it could end with nothing.
        question: dict[str, object] = {}
        if workbench.can_decide(ctx.usage.requests):
            question = self.saved.questions.before_saving(
                about, work.lists, sees_pictures=workbench.sees_pictures
            )
        if question:
            return Answer(
                {**question, **changed, **new},
                (*again.steps, NOT_ACCEPTED),
            )
        self._keep(work, given, details, about)
        if workbench.without_wikiart and self.saved.needs_wikiart(work.is_looked_up):
            workbench.is_over = True
            step = waits_for_wikiart(work.known.title)
            return Answer({"waits": step.text}, (*again.steps, step))
        if changed:
            changed["check_your_notes"] = CHECK_YOUR_NOTES
        asked = self.saved.questions.after_saving(about)
        if asked.keys() & {"in_another_language", "name_missing"}:
            more = self.saved.questions.asked_for_tags or bool(self.saved.late)
            self.saved.to_correct = ToCorrect(given, match, with_choices=more)
        return Answer(
            {"saved": KEPT, **changed, **asked, **new},
            (
                *again.steps,
                details_saved(work.known.title),
            ),
        )

    def _keep(
        self, work: Work, given: Given, details: Checked, about: Unsettled
    ) -> None:
        """Keep the details with what Artwall tells below the notes."""
        added = tuple(artwalls_notes(work, given, details, about))
        self.saved.curation = replace(details.curation, artwalls_notes=added)
        self.saved.in_another_language = len(about.in_another_language)

    async def _correct(
        self, workbench: Workbench, work: Work, again: Given, before: ToCorrect
    ) -> Answer:
        """Keep the details from before with the names that they lacked, and with the
        texts that are in the right language now. Nothing else of them changes, so
        nothing has to come first."""
        given = corrected(
            before.given, again, workbench.language, with_choices=before.with_choices
        )
        details = await checked(workbench, work, given, before.match)
        self._keep(
            work, given, details, await unsettled(workbench, work, given, details)
        )
        self.saved.to_correct = replace(before, given=given)
        return Answer({"saved": KEPT}, (details_saved(work.known.title),))

    async def _work(self, workbench: Workbench) -> Work:
        """Return the work of the task as it is now, or refuse when it is gone or no art
        any more."""
        library, work = workbench.library, self.artwork_id
        known = await run_in_threadpool(library.catalog.curators_art.find, work)
        stored = await run_in_threadpool(library.catalog.find, work)
        if known is None or stored is None or stored.kind != "art":
            raise RefusedError(NOT_ACCEPTED, NO_WORK)
        workbench.tells_of([known], with_notes=False)
        lists = await run_in_threadpool(library.catalog.lists.lists)
        return Work(known, stored, self.choices, lists)


def save_details_tool(
    artwork_id: str, saved: Saved, choices: Choices = EVERYTHING
) -> Callable[..., Awaitable[Answer]]:
    """Return the tool for the work of a task, which looks at what the user chose.
    It keeps what it accepts in saved, until the task is done."""
    saving = _Saving(artwork_id, saved, choices)

    # Pydantic AI gives the model the fields of a single object as inputs of their own.
    async def save_details(ctx: RunContext[Workbench], given: Given) -> Answer:
        """Save what you found for the work of this task. Its style, tags, and
        collections have to be names that are in the lists. Saving again replaces what
        you saved before."""
        return await saving.save(ctx, given)

    return save_details
