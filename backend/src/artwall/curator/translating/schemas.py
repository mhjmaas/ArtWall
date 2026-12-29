"""The requests about orders for translations, and what is told about them."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from artwall.catalog.translating.store import Translations
from artwall.languages.asked import AskedLanguage


class OrderInput(BaseModel):
    """What to order."""

    model_config = ConfigDict(extra="forbid")

    language: AskedLanguage


class WorkInput(BaseModel):
    """The artwork to translate, and into which language."""

    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=4_000)]
    language: AskedLanguage


def told_about(
    now: Translations, sources_of: Callable[[Iterable[int]], list[str]]
) -> dict[str, Any]:
    """Tell what is lacking in the language of Artwall, and how far the orders are, with
    the sources that they wait for by their steps.

    Translations are only offered to who switched the language of works that were there:
    works can lack a text in the only language that somebody ever used."""
    lacking = now.lacking
    return {
        "language": now.language,
        "is_offered": now.has_switched and lacking is not None and lacking.works > 0,
        "works_lacking": None if lacking is None else lacking.works,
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
                "waits_for": sources_of(one.waits_for) if one.waits_for else [],
            }
            for one in now.orders
        ],
    }
