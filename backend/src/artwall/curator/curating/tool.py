"""The tool with which the Curator saves the details of its artwork. It keeps the
rules of curating, so that no answer of the model gets around them.

It only puts them together: checking.py has what is accepted, asking_again.py and
questions.py what comes before a save is kept, and notes.py what the user reads.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.catalog.choices import EVERYTHING, Choices
from artwall.catalog.curation import Curation
from artwall.curator.curating.asking_again import (
    AskedAgain,
    answered_since,
    ask_again,
)
from artwall.curator.curating.checking import Work, checked, match_in
from artwall.curator.curating.given import Given
from artwall.curator.curating.notes import notes_of
from artwall.curator.curating.questions import Questions, unsettled
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.curator.tools.answers import Answer, refusal
from artwall.curator.tools.places import named
from artwall.curator.workbench import Workbench
from artwall.lookup.spent import SourceSpentError

NO_WORK = "This work is no longer among the user's art, so there is nothing to save."
KEPT = "Kept. The details are saved once you are done."
WAITS = "Saved nothing yet: {work} waits until WikiArt can be asked again"
CHECK_YOUR_NOTES = (
    "Artwall did what “changed” tells. Only when your notes say something else, save"
    " the details again with everything else the same, and notes that are right."
)


@dataclass
class Saved:
    """What the tool accepted for the work of its task, saved once that ends, and what it
    keeps between two saves."""

    curation: Curation | None = None
    questions: Questions = field(default_factory=Questions)
    late: dict[str, object] = field(default_factory=dict)
    """What the source of a match told only while saving. It does not tell that again,
    so the next answer has it, whatever that is."""

    def forget(self) -> None:
        """Forget all of it, because the task starts again."""
        self.curation, self.questions, self.late = None, Questions(), {}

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
        workbench.doing("Saving the details")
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
                failed=frozenset({*again.failed, NOT_ACCEPTED}),
            )
        notes = notes_of(work, given, details, about)
        self.saved.curation = replace(details.curation, notes=notes)
        if workbench.without_wikiart and self.saved.needs_wikiart(work.is_looked_up):
            workbench.is_over = True
            step = WAITS.format(work=named(work.known))
            return Answer(
                {"waits": step}, (*again.steps, step), failed=frozenset(again.failed)
            )
        if changed:
            changed["check_your_notes"] = CHECK_YOUR_NOTES
        asked = self.saved.questions.after_saving(about)
        return Answer(
            {"saved": KEPT, **changed, **asked, **new},
            (*again.steps, f"Saved the details of {named(work.known)}"),
            failed=frozenset(again.failed),
        )

    async def _work(self, workbench: Workbench) -> Work:
        """Return the work of the task as it is now, or refuse when it is gone or no art
        any more."""
        catalog = workbench.library.catalog
        known = await run_in_threadpool(catalog.curators_art.find, self.artwork_id)
        stored = await run_in_threadpool(catalog.find, self.artwork_id)
        if known is None or stored is None or stored.kind != "art":
            raise RefusedError(NOT_ACCEPTED, NO_WORK)
        workbench.tells_of([known])
        lists = await run_in_threadpool(catalog.lists.lists)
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
