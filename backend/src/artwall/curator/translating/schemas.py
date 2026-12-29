"""The requests about orders for translations, and what is told about them."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from artwall.catalog.translating.store import RetryWhat, Translations
from artwall.curator.queue.now import TranslatingState
from artwall.languages.asked import AskedLanguage


class OrderInput(BaseModel):
    """What to order."""

    model_config = ConfigDict(extra="forbid")

    language: AskedLanguage


class EverythingInput(OrderInput):
    """The same for all works."""

    again: bool = False
    """The Curator makes again what it translated before, beside what is missing."""


class RetryInput(BaseModel):
    """What to translate once more, because it did not work."""

    model_config = ConfigDict(extra="forbid")

    language: AskedLanguage
    what: RetryWhat
    source: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    """The source that did not answer, or None for all of them."""


class WorkInput(BaseModel):
    """The artwork to translate, and into which language."""

    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=4_000)]
    language: AskedLanguage


def told_about(
    now: Translations,
    sources_of: Callable[[Iterable[int]], list[str]],
    curator: TranslatingState,
    *,
    has_model: bool,
) -> dict[str, Any]:
    """Tell what is lacking in the language of Artwall, and how far the orders are, with
    the sources that they wait for by their steps.

    Translations are only offered to who switched the language of works that were there:
    works can lack a text in the only language that somebody ever used."""
    lacking = now.lacking
    # Without a model, nothing waits by itself: the queue lets go of it soon.
    waits_itself = has_model and now.by_itself.works > 0
    waiting_here = now.by_itself.by_language.get(now.language, 0) if waits_itself else 0
    is_offered = now.has_switched and bool(
        lacking and (lacking.works > waiting_here or lacking.names)
    )
    each = curator.seconds_a_work
    # The queue only looks once in a while whether it has a model.
    waits_for = curator.waits_for if has_model else "no-model"
    return {
        "language": now.language,
        "is_offered": is_offered,
        "works_lacking": None if lacking is None else lacking.works,
        # The styles, tags, collections, and suggestions for them.
        "names_lacking": None if lacking is None else lacking.names,
        # The Curator can translate them.
        "has_model": has_model,
        # How long it takes for the works, or null while nobody knows.
        "seconds": round(each * lacking.works)
        if has_model and each is not None and lacking is not None
        else None,
        # The Curator can do what is left of an order that only asked the sources.
        "can_do_the_rest": is_offered and has_model and now.is_only_fetched,
        # Nothing is missing, and the Curator could make its translations again.
        "can_translate_again": lacking is not None
        and lacking.can_make_again
        and not waits_itself,
        # What the Curator translates again without an order, after another match.
        "by_itself": {
            "works": now.by_itself.works,
            "languages": list(now.by_itself.by_language),
            "curator_waits_for": waits_for,
        }
        if waits_itself
        else None,
        "can_fetch": lacking is not None and lacking.can_fetch,
        "unanswered": []
        if lacking is None
        else [
            {"source": source, "works": works}
            for source, works in lacking.unanswered.items()
        ],
        "orders": [
            {
                "language": one.language,
                "works": one.works,
                "done": one.done,
                "by_curator": one.by_curator,
                "step": one.step,
                "names": one.names,
                "names_done": one.names_done,
                "waits_for": sources_of(one.waits_for) if one.waits_for else [],
                "curator_waits_for": waits_for if one.by_curator else None,
            }
            for one in now.orders
        ],
    }
