"""Web search as Artwall has it: the settings, what is left of the month, and the
answers that were kept, whichever service searches."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Literal, Protocol

from fastapi.concurrency import run_in_threadpool
from pydantic import TypeAdapter, ValidationError

from artwall.artworks.search_text import name_key
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.web import searxng, tavily
from artwall.lookup.web.exceptions import (
    CreditsSpentError,
    KeyRefusedError,
    MonthSpentError,
    NotConnectedError,
    SwitchedOffError,
    UnreadableWebSearchError,
)
from artwall.lookup.web.found import Found
from artwall.lookup.web.months import MonthlyCount
from artwall.lookup.web.searxng import SearXNG
from artwall.lookup.web.service import ServiceClient
from artwall.lookup.web.settings import Engine, WebSettings, WebSettingsStore
from artwall.lookup.web.tavily import Tavily

State = Literal["off", "spent", "ready"]
_FOUND = TypeAdapter(Found)
_log = logging.getLogger(__name__)


class SearchEngine(Protocol):
    """A service that searches the web. Nothing above it knows which one it is."""

    async def search(self, words: str) -> Found:
        """Search the web. Raises ServiceError."""

    async def check(self) -> None:
        """Find out whether it can be used, without counting a search. Raises
        ServiceError."""


class Allowance(Protocol):
    """How much whoever searches may still search, besides the month."""

    def take(self, per_work: int) -> None:
        """Take one search, or raise what tells that there is none left."""

    def give_back(self) -> None:
        """Take it off again, because it never reached the service."""


class WebSearch:
    """One for as long as Artwall runs, because the count is for all requests."""

    def __init__(
        self, data_dir: Path, courtesy: Courtesy, tavily_address: str = ""
    ) -> None:
        self.settings = WebSettingsStore(data_dir)
        self.count = MonthlyCount(data_dir)
        self._courtesy = courtesy
        self._tavily = tavily_address
        """Where Tavily is. Tests have their own."""

    def state(self) -> State:
        """Tell whether the web can be searched now, and if not, whether that is
        because the searches of the month are used up."""
        try:
            settings = self.settings.get()
        except UnreadableWebSearchError:
            return "off"  # The page tells what is wrong.
        if not (settings.enabled and settings.connected):
            return "off"
        left = self.count.left(settings.engine, settings.per_month)
        return "spent" if left == 0 else "ready"

    def service_name(self) -> str:
        """Return what the service in use is called in the notes."""
        engine = self.settings.get().engine
        return tavily.NAME if engine == "tavily" else searxng.NAME

    def spent_until(self) -> date | None:
        """Return when the searches start again, while they are used up."""
        return self.count.starts_again() if self.state() == "spent" else None

    async def check(self, engine: Engine, credential: str) -> WebSettings:
        """Find out whether a key or an address works, and store the one that does,
        switched on. Others change nothing. Raises ServiceError."""
        async with self._client(engine, credential, Priority.BY_HAND) as client:
            await self._engine(engine, credential, client).check()
        return await run_in_threadpool(self._connect, engine, credential)

    def _connect(self, engine: Engine, credential: str) -> WebSettings:
        before = self.settings.get()
        if engine != before.engine or credential != before.key:
            # Another key has credits of its own.
            self.count.try_again(engine)
        return self.settings.change(lambda now: now.connected_to(engine, credential))

    def set_limits(self, per_work: int, per_month: int | None) -> WebSettings:
        """Store how much may be searched."""
        before = self.settings.get()
        most = before.per_month
        if per_month != most and (
            most is None or per_month is None or per_month > most
        ):
            # Without a limit before, any new one says that there is more.
            self.count.try_again(before.engine)
        return self.settings.change(
            lambda now: replace(now, per_work=per_work, per_month=per_month)
        )

    async def search(self, words: str, allowance: Allowance) -> Found:
        """Search for the Curator, unless the answer was kept, which costs nothing.
        Raises WebSearchError."""
        settings = await run_in_threadpool(self.settings.get)
        if not settings.enabled:
            raise SwitchedOffError
        where = settings.address if settings.engine == "searxng" else ""
        kept_as = f"web search: {settings.engine} {where} {name_key(words)}"
        # Tasks that want the same at the same time ask for it once.
        async with self._courtesy.one_at_a_time(kept_as):
            kept = await run_in_threadpool(self._kept, kept_as)
            if kept is not None:
                return kept
            found = await self._ask(settings, words, Priority.CURATOR, allowance)
            await run_in_threadpool(self._keep, kept_as, found)
        return found

    async def test(self, words: str) -> Found:
        """Search because the user tries it out, also while it is switched off. Raises
        WebSearchError."""
        settings = await run_in_threadpool(self.settings.get)
        return await self._ask(settings, words, Priority.BY_HAND)

    async def _ask(
        self,
        settings: WebSettings,
        words: str,
        priority: Priority,
        allowance: Allowance | None = None,
    ) -> Found:
        """Search now, and count it before it is sent."""
        engine = settings.engine
        credential = settings.key if engine == "tavily" else settings.address
        if not credential:
            raise NotConnectedError
        if settings.key_refused and priority is Priority.CURATOR:
            # Asking again for every work would only use up the month.
            raise KeyRefusedError
        # Without waiting in between, so that several searches at once cannot take
        # more than there is, and one that is cancelled is always given back.
        if allowance is not None:
            allowance.take(settings.per_work)
        try:
            counted_for = self.count.take(engine, settings.per_month)
        except MonthSpentError:
            if allowance is not None:
                allowance.give_back()
            raise
        client = None
        try:
            async with self._client(engine, credential, priority) as client:
                found = await self._engine(engine, credential, client).search(words)
            if settings.key_refused:
                await run_in_threadpool(self._note_refused, credential, False)
            return found
        except KeyRefusedError:
            await run_in_threadpool(self._note_refused, credential, True)
            raise
        except CreditsSpentError:
            now = await run_in_threadpool(self.settings.get)
            if now.key != credential:
                raise  # The user gave another key meanwhile, which has its own.
            self.count.nothing_left(engine)
            raise MonthSpentError(self.count.starts_again()) from None
        finally:
            if client is None or not client.reached:
                self.count.give_back(engine, counted_for)
                if allowance is not None:
                    allowance.give_back()

    def _note_refused(self, key: str, refused: bool) -> None:
        """Keep whether Tavily refuses the key, unless there is another one by now."""
        self.settings.change(
            lambda now: replace(now, key_refused=refused) if now.key == key else now
        )

    @asynccontextmanager
    async def _client(
        self, engine: Engine, credential: str, priority: Priority
    ) -> AsyncIterator[ServiceClient]:
        """Open what asks the service in its turns. Each SearXNG has turns of its own,
        so that a user who corrects the address does not wait for the wrong one."""
        name = f"Your {searxng.NAME}" if engine == "searxng" else tavily.NAME
        limits = searxng.LIMITS if engine == "searxng" else tavily.LIMITS
        where = credential if engine == "searxng" else ""
        pacer = self._courtesy.pacer_of(f"web search: {engine} {where}", limits)
        async with ServiceClient(engine, name, pacer, priority) as client:
            yield client

    def _engine(
        self, engine: Engine, credential: str, client: ServiceClient
    ) -> SearchEngine:
        if engine == "tavily":
            return Tavily(client, self._tavily, credential)
        return SearXNG(client, credential)

    def _kept(self, kept_as: str) -> Found | None:
        try:
            kept = self._courtesy.answers.get(kept_as, "json")
            return None if kept is None else _FOUND.validate_json(kept)
        except (OSError, ValidationError):
            return None  # It is asked again.

    def _keep(self, kept_as: str, found: Found) -> None:
        try:
            content = _FOUND.dump_json(found)
            self._courtesy.answers.put(kept_as, "json", content)
        except OSError as error:
            _log.warning("A web search could not be kept: %s", error.strerror)
