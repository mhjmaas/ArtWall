"""Getting the details of a result that its search did not ask for."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.results.recent import FoundResult, RecentResults
from artwall.lookup.search import with_details
from artwall.lookup.sources.store import SourceStore


async def completed(
    reference: str,
    sources: SourceStore,
    recent: RecentResults,
    courtesy: Courtesy,
    *,
    priority: Priority = Priority.BY_HAND,
) -> FoundResult | None:
    """Return a result of a recent search with all its details, and keep it so, or
    None when it is not known any more. Raises SourceError."""
    found = recent.get(reference)
    if found is None or found.result.details_id is None:
        return found
    # The kept source has no keys.
    source = await run_in_threadpool(sources.get, found.source.id)
    result = await with_details(source, found.result, courtesy, priority=priority)
    recent.complete(reference, result)
    return recent.get(reference)
