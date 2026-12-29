"""The tool with which the Curator saves the translation of a work. It keeps the rules,
so that no answer of the model gets around them, and accepts each text by itself."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import replace

from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import RunContext, Tool, ToolDefinition

from artwall.artworks.texts import Text
from artwall.catalog.saving.edit import MAX_LENGTHS
from artwall.catalog.translating.translated import LongPart
from artwall.core.codes import told
from artwall.curator.curating.naming.titles import GivenTitle
from artwall.curator.steps import Step
from artwall.curator.tools.answers import Answer, reported
from artwall.curator.translating.checking import (
    Refusal,
    checked,
    is_no_answer,
    tells_about_the_task,
)
from artwall.curator.translating.translation import Translation
from artwall.curator.workbench import Workbench
from artwall.curator.writing import told_language
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.quotation_marks import without_marks_around
from artwall.languages.telling import language_of
from artwall.lookup.results.found_text import clean_line

REFUSED = Step(told("translation-refused"), "Its translation could not be used")


def texts_translated(texts: Sequence[str]) -> Step:
    """Some texts of the work were translated, by the names of what was left."""
    parts = [one for one in texts if not one.startswith("reason")]
    if len(parts) < len(texts):
        parts.append("reasons")
    return Step(
        told("texts-translated", parts=parts), f"Translated its {', '.join(parts)}"
    )


_NO_TITLE = Refusal("empty", "Give the title on one line, and nothing else.")
_WHICH_LANGUAGE = "Also tell which language the original is in, as {name}_language."


class GivenReason(BaseModel):
    """The translation of one reason."""

    model_config = ConfigDict(extra="ignore")

    number: int = Field(description="The number of the original.")
    text: str


class Given(BaseModel):
    """What the model gives. Each text is by itself, so any of them can be left out."""

    model_config = ConfigDict(extra="ignore")

    title: str = ""
    title_language: str = Field("", description="The language of the original title.")
    description: str = ""
    description_language: str = Field(
        "", description="The language of the original description."
    )
    notes: str = ""
    notes_language: str = Field("", description="The language of the original notes.")
    reasons: list[GivenReason] = Field(default_factory=list)


def save_translation_tool(translation: Translation) -> Tool[Workbench]:
    """Return the tool for a work, which keeps what it accepts in its translation."""

    # Pydantic AI gives the model the fields of a single object as inputs of their own.
    async def save_translation(ctx: RunContext[Workbench], given: Given) -> Answer:
        """Save the translations. Each text is kept by itself, so when one is refused,
        only that one has to come again."""
        before = translation.left
        # A long text takes a moment, in which the rest of Artwall goes on.
        refused = await run_in_threadpool(_accept, translation, given)
        left = translation.left
        # Nothing more can come of it, so the model is not asked again.
        ctx.deps.is_over = translation.is_done
        saved = [one for one in before if one not in left]
        answer = {
            "saved": saved,
            "refused": {name: one.why for name, one in refused.items()},
            "still_to_save": left,
        }
        step = texts_translated(saved) if saved else REFUSED
        return Answer({name: one for name, one in answer.items() if one}, (step,))

    async def prepare(_: RunContext[Workbench], tool: ToolDefinition) -> ToolDefinition:
        """Offer only the inputs for what is still to be saved."""
        wanted = set(_inputs_for(translation))
        schema = tool.parameters_json_schema
        inputs = {
            name: one for name, one in schema["properties"].items() if name in wanted
        }
        return replace(tool, parameters_json_schema={**schema, "properties": inputs})

    return Tool(reported(save_translation), prepare=prepare)


def _inputs_for(translation: Translation) -> Iterator[str]:
    if translation.title:
        yield from ("title", "title_language")
    for part, (language, _) in translation.texts.items():
        yield part
        if language == NOT_KNOWN:
            yield f"{part}_language"
    if translation.reasons:
        yield "reasons"


def _accept(translation: Translation, given: Given) -> dict[str, Refusal]:
    """Take over each text that is right, and return what is wrong with the others."""
    refused: dict[str, Refusal] = {}
    if translation.title and (refusal := _accept_title(translation, given)):
        refused["title"] = refusal
    texts = {
        "description": (given.description, given.description_language),
        "notes": (given.notes, given.notes_language),
    }
    for part, (language, original) in tuple(translation.texts.items()):
        text, told_as = texts[part]
        if text or told_as:
            language = told_language(told_as) if language == NOT_KNOWN else language
            refusal = _accept_text(translation, part, original, language, text)
            if refusal:
                refused[part] = refusal
    for reason in given.reasons:
        one = translation.reasons.get(reason.number)
        if one is None:
            continue
        found = checked(one.text, reason.text, one.language, translation.language)
        if found.refusal:
            refused[f"reason {reason.number}"] = found.refusal
        else:
            translation.accept_reason(reason.number, found.text)
    return refused


def _accept_text(
    translation: Translation, part: LongPart, original: Text, language: str, given: str
) -> Refusal | None:
    if language == translation.language and language_of(original.text) == NOT_KNOWN:
        translation.accept_text(part, original, language, None)
        return None
    given = given or translation.without_language.get(part, "")
    found = checked(original.text, given, language, translation.language)
    if found.refusal is not None:
        return found.refusal
    asks = _asks_for_language(translation, part, given, language == NOT_KNOWN)
    translation.accept_text(part, original, language, found.text, is_done=not asks)
    return _which_language(part) if asks else None


def _accept_title(translation: Translation, given: Given) -> Refusal | None:
    if not given.title and not given.title_language:
        return None
    title = without_marks_around(clean_line(given.title))
    title = title or translation.without_language.get("title", "")
    # A title can be a number, or be called "None" itself.
    is_nothing = is_no_answer(title) and title != translation.title
    is_wrong = (
        (bool(title) and is_nothing)
        or len(title) > MAX_LENGTHS["title"]
        or tells_about_the_task(translation.title, title, translation.language)
    )
    if is_wrong:
        return _NO_TITLE
    settled = translation.settle(GivenTitle(title, told_language(given.title_language)))
    if settled.lacks_title:
        return _NO_TITLE
    asks = _asks_for_language(translation, "title", title, settled.lacks_language)
    translation.accept_title(settled, is_done=not asks)
    return _which_language("title") if asks else None


def _asks_for_language(
    translation: Translation, part: str, given: str, is_lacking: bool
) -> bool:
    """Tell whether to ask which language an original is in, which is done once: a title
    can belong to several, and the translation is good without."""
    if not is_lacking or part in translation.without_language:
        return False
    translation.without_language[part] = given
    return True


def _which_language(part: str) -> Refusal:
    return Refusal("empty", _WHICH_LANGUAGE.format(name=part))
