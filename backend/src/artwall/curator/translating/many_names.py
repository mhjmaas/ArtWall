"""Translating the names of artists and lists for an order, many in one task."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import Literal, NamedTuple

from artwall.catalog.translating.names import EntryKey, GivenName
from artwall.catalog.translating.names_queue import TranslatingNames
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.translating.names import Names, names_task


class NamesOutcome(NamedTuple):
    """What came of translating names."""

    result: Literal["done", "lost", "refused", "no-model"]
    """The task ran, the model did not answer, or its server refused this very request,
    or there is none."""
    given: Sequence[GivenName] = ()
    """What is right, which counts whatever the result is."""
    left: Sequence[EntryKey] = ()
    """The names of which something is still missing. Those have had a try."""


@dataclass(frozen=True)
class TranslateNames:
    """Translates the names that the queue takes."""

    curator: Curator

    async def __call__(self, one: TranslatingNames) -> NamesOutcome:
        """Translate the names that are still lacking. What comes of it is not kept
        yet."""
        store = self.curator.library.catalog.translations.names
        names = Names(one.language)
        look_up = partial(store.lacking, one.language, one.keys)
        task = names_task(names, look_up, with_texts=True)
        try:
            ways = replace(await self.curator.ways(), code=False)
            outcome = await self.curator.run(task, ways=ways, keep_steps=False)
        except NoModelError:
            return NamesOutcome("no-model")
        left = [name.key for name in names.left.values()]
        if outcome.problem == "unreachable":
            result = "refused" if outcome.was_refused else "lost"
            return NamesOutcome(result, names.accepted, left)
        return NamesOutcome("done", names.accepted, left)
