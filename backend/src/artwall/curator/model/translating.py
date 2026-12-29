"""Trying out how a model writes in the language of Artwall, by a text that it
translates.

Artwall checks what it can: that a translation was saved, its language, and its years.
Whether it reads well only a user can tell, so the test keeps both texts to show."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.usage import UsageLimits

from artwall.core.codes import ToldCode, told
from artwall.curator.model.examples import EXAMPLE_TEXT
from artwall.curator.model.problems import FAILURES
from artwall.curator.texts import MAX_ACCEPTED, fitted, plain
from artwall.curator.writing import ONE_TEXT_TO_TRANSLATE, told_about
from artwall.languages.offered import ENGLISH, NOT_KNOWN
from artwall.languages.telling import stray_in, written_in
from artwall.languages.years import wrong_years

# No test needs more than a few requests; a model that keeps asking does not pass.
FEW_REQUESTS = UsageLimits(request_limit=4)
MAX_TRANSLATION = 3 * len(EXAMPLE_TEXT)
"""How much of a translation is kept. A good one is never so long, and a model can
repeat itself without end."""
_SAVE = (
    "Save the translation with the tool save_translation. Then say that you are done."
)


@dataclass(frozen=True)
class TriedWriting:
    """How a model did when it was to write in a language."""

    language: str
    """The one that Artwall was in, by its code."""
    passed: bool
    note: ToldCode | None = None
    """What is wrong with the translation, as far as Artwall can tell."""
    original: str = ""
    """The made-up text, in English. Empty when the model was not asked."""
    translation: str = ""
    """What the model saved, as plain text. It can be empty."""
    translation_language: str = NOT_KNOWN
    """The language that this is in, which can be another one."""


def not_tried(language: str) -> TriedWriting:
    """Return what a test tells of a model that does not answer."""
    return TriedWriting(language, False, told("not-tried"))


async def try_writing(model: Model, language: str) -> TriedWriting:
    """Have the model translate the made-up text. Whatever goes wrong, it is only this
    that did not pass."""
    saved = await _translated(model, language)
    # A long one takes a moment, in which the rest of Artwall goes on.
    return await run_in_threadpool(_looked_at, saved[:MAX_ACCEPTED], language)


def _looked_at(saved: str, language: str) -> TriedWriting:
    text = plain(saved)
    note = _wrong_with(text, language)
    return TriedWriting(
        language,
        passed=note is None,
        note=note,
        original=EXAMPLE_TEXT,
        translation=fitted(text, MAX_TRANSLATION),
        translation_language=written_in(text, language) if text else NOT_KNOWN,
    )


async def _translated(model: Model, language: str) -> str:
    """Return what the model saved last, or nothing."""
    saved = [""]
    agent = Agent(model, retries=1)

    @agent.tool_plain
    def save_translation(text: str) -> str:
        """Save the translation of the text."""
        saved.append(text)
        return "Saved."

    told_how = told_about(ONE_TEXT_TO_TRANSLATE, language, original=ENGLISH)
    try:
        await agent.run(
            f"{told_how} {_SAVE}\n\n{EXAMPLE_TEXT}", usage_limits=FEW_REQUESTS
        )
    except FAILURES:
        # What it saved before that is a translation all the same.
        pass
    return saved[-1]


def _wrong_with(text: str, language: str) -> ToldCode | None:
    if not text:
        return told("translation-not-saved")
    if stray := stray_in(text, language):
        return told("translation-in-another-language", language=stray.language)
    if years := wrong_years(EXAMPLE_TEXT, text, ENGLISH, language).missing:
        return told("translation-without-years", years=years)
    return None
