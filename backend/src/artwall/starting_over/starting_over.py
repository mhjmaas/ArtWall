"""Starting over: an empty catalog that the art is scanned into, and the first-time
setup from its beginning.

The art is never touched, and neither are the thumbnails, which are named by what is in
a picture and so fit the new catalog as well.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence

from fastapi.concurrency import run_in_threadpool

from artwall.catalog.store import Catalog
from artwall.curator.lists.proposing import ListProposing
from artwall.curator.log import CuratorLog
from artwall.curator.queue.runner import CuratorQueue
from artwall.curator.translating.runner import TranslationOrders
from artwall.first_setup.store import SetupStore
from artwall.scanning.lifecycle import ScanManager
from artwall.sending.frames.household import Household


class NotEverythingRemovedError(Exception):
    """The catalog is empty, but another file could not be removed."""


class StartingOver:
    """Empties what Artwall keeps while it runs, so that nobody has to restart it."""

    def __init__(
        self,
        catalog: Catalog,
        scan_manager: ScanManager,
        queue: CuratorQueue,
        translating: TranslationOrders,
        proposing: ListProposing,
        curator_log: CuratorLog,
        setup: SetupStore,
        household: Household,
        drop_pictures_to_add: Callable[[], None],
        remove_settings: Sequence[Callable[[], None]],
    ) -> None:
        """Take what removes each of the settings that a user can have removed too,
        except for the Frames, which the household forgets."""
        self._catalog = catalog
        self._scan_manager = scan_manager
        self._queue = queue
        self._translating = translating
        self._proposing = proposing
        self._curator_log = curator_log
        self._setup = setup
        self._household = household
        self._drop_pictures_to_add = drop_pictures_to_add
        self._remove_settings = remove_settings
        self._turn = asyncio.Lock()

    async def start_over(self, *, settings_too: bool) -> None:
        """Empty the catalog, and remove the settings and keys too if asked to.

        Raises CatalogNotEmptiedError, and then nothing has changed, or
        NotEverythingRemovedError.
        """
        async with self._turn:
            await self._proposing.forget()
            # Nobody may save what they found in the old catalog.
            async with self._queue.at_rest(), self._translating.at_rest():
                # First, because only this can fail for lack of space for the copy.
                await run_in_threadpool(
                    self._scan_manager.start_over, self._catalog.start_over
                )
                try:
                    await self._forget(settings_too)
                except OSError as error:
                    raise NotEverythingRemovedError from error

    async def _forget(self, settings_too: bool) -> None:
        # First, so that the setup opens for the empty catalog, whatever fails after.
        await run_in_threadpool(self._setup.forget)
        await run_in_threadpool(self._drop_pictures_to_add)
        if settings_too:
            await run_in_threadpool(self._curator_log.switch, False)
            for remove in self._remove_settings:
                await run_in_threadpool(remove)
            await self._household.forget_all()
        else:
            await run_in_threadpool(self._curator_log.clear)
