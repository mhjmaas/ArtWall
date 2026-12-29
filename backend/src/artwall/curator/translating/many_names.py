"""Translating the names of artists and lists for an order, many in one task."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import NamedTuple

from artwall.catalog.translating.names.named import EntryKey, GivenName
from artwall.catalog.translating.names.queue import TranslatingNames
from artwall.curator.curator import Curator
from artwall.curator.exceptions import NoModelError
from artwall.curator.translating.names import Names, names_task
from artwall.curator.translating.work import Result


class NamesOutcome(NamedTuple):
    """What came of translating names."""

    result: Result
    given: Sequence[GivenName] = ()
    """What is right, which counts whatever the result is."""
    left: Sequence[EntryKey] = ()
    """The names of which something is still missing."""


@dataclass(frozen=True)
class NamesTranslator:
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
        result: Result = "failed" if left else "done"
        if outcome.problem == "unreachable":
            result = "lost"
        return NamesOutcome(result, names.accepted, left)
