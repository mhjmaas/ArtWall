"""The references by which the model names what its task found."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import Field

from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_THERE
from artwall.curator.workbench import Workbench
from artwall.lookup.results.recent import FoundResult

# Longer than a reference, because models write the title of the result beside it.
Reference = Annotated[str, Field(max_length=2_000)]
UNKNOWN_REFERENCE = "There is no found result with this reference."


def reference_in(workbench: Workbench, text: str) -> str:
    """Return the one reference of this task that a text has in it, as each tool reads
    what the model gives it. With none, or more than one, the text stays as it is,
    which is no reference. One that is only a part of a word does not count."""
    named = [one for one in workbench.references if one in text and _apart(one, text)]
    return named[0] if len(named) == 1 else text


def result_of(workbench: Workbench, text: str) -> FoundResult | None:
    """Return the result of this task that a text names by its reference."""
    reference = reference_in(workbench, text)
    if reference not in workbench.references:
        return None
    return workbench.library.recent.get(reference)


def result_in_task(workbench: Workbench, text: str) -> FoundResult:
    """Return the result of this task that a text names, or refuse."""
    found = result_of(workbench, text)
    if found is None:
        raise RefusedError(NOT_THERE, UNKNOWN_REFERENCE)
    return found


def _apart(reference: str, text: str) -> bool:
    """Tell whether no letter or digit is right beside it. A dash or underscore can be:
    references have those themselves, so they do not end a word here."""
    letter = "[A-Za-z0-9]"
    return bool(re.search(f"(?<!{letter}){re.escape(reference)}(?!{letter})", text))
