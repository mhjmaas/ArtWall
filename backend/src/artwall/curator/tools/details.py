"""The details of a result that its source leaves out of a search."""

from __future__ import annotations

import asyncio

from artwall.curator.workbench import Workbench
from artwall.lookup.client import SourceError
from artwall.lookup.pace import Priority
from artwall.lookup.recent_results import FoundResult
from artwall.lookup.spent import SourceSpentError
from artwall.lookup.wikiart.details import completed

SECONDS_FOR_DETAILS = 20.0
"""How long details may take that a task can do without."""


async def with_details(workbench: Workbench, found: FoundResult) -> FoundResult:
    """Return a result with all its details, which a search leaves out for some.
    Without an answer to that, it stays as it is. Raises SourceSpentError."""
    try:
        return await _completed(workbench, found)
    except SourceSpentError:
        raise
    except SourceError:
        return found


async def with_details_if_quick(
    workbench: Workbench, found: FoundResult
) -> FoundResult:
    """Return a result with all its details when they are quick to get, and otherwise as
    it is. It is for details that a task can do without, so it never ends the task: not
    when an hour is spent, and not for a slow source."""
    try:
        async with asyncio.timeout(workbench.seconds_for(SECONDS_FOR_DETAILS)):
            return await _completed(workbench, found)
    except (SourceError, TimeoutError):  # A spent hour is a SourceError too.
        return found


async def _completed(workbench: Workbench, found: FoundResult) -> FoundResult:
    """Ask the source of a result for more details, if it has any. Raises
    SourceError."""
    library = workbench.library
    full = await completed(
        found.reference,
        library.sources,
        library.recent,
        library.courtesy,
        priority=Priority.CURATOR,
    )
    return full or found
