"""Signing in to WikiArt, with one session for every request.

WikiArt gives 10 sessions an hour, so Artwall never signs in for each search, also
when several start at once.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from artwall.lookup.sources.source import Codes

SignIn = Callable[[Codes], Awaitable[str]]
"""Signs in with the keys, and returns the session. Raises KeysRefusedError."""
NEW_SECONDS = 600.0
"""For how long a session that never worked counts as new."""


class KeysRefusedError(Exception):
    """WikiArt does not accept the keys."""


class Sessions:
    """Keeps the session, for as long as Artwall runs."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._codes: Codes | None = None
        """The keys of the session, or those that were refused."""
        self._session: str | None = None
        self._worked = False
        """WikiArt answered with the session, so it is one that can end."""
        self._since = 0.0
        self._asking: set[asyncio.Task[str]] = set()
        """Those that ask for the session now, also for users who have left."""

    @property
    def signed_in(self) -> bool:
        """Whether there is a session, so that nobody has to sign in."""
        return self._session is not None

    async def get(self, codes: Codes, sign_in: SignIn) -> str:
        """Return the session of the keys, and sign in only when there is none.

        Keys that were refused are not tried again, until a user has them checked.
        Signing in goes on when who asked for it leaves, because WikiArt gives few
        sessions and the next one to ask needs it as well.
        """
        asking = asyncio.create_task(self._get(codes, sign_in))
        self._asking.add(asking)
        asking.add_done_callback(self._asked)
        await asyncio.wait((asking,))
        return asking.result()

    def _asked(self, asking: asyncio.Task[str]) -> None:
        self._asking.discard(asking)
        if not asking.cancelled():
            asking.exception()  # Who left does not hear of it, which is fine.

    async def _get(self, codes: Codes, sign_in: SignIn) -> str:
        async with self._lock:
            if codes == self._codes:
                if self._session is None:
                    raise KeysRefusedError
                return self._session
            return await self._new(codes, sign_in)

    async def check(self, codes: Codes, sign_in: SignIn) -> None:
        """Sign in with the keys, whatever is known of them, and use the session."""
        async with self._lock:
            before = self._codes, self._session
            try:
                await self._new(codes, sign_in)
            except KeysRefusedError:
                # Those that are in use still work.
                if before[1] is not None and before[0] != codes:
                    self._codes, self._session = before
                raise

    def worked(self, session: str) -> None:
        """Note that WikiArt answered with this session."""
        if session == self._session:
            self._worked = True

    def ended(self, session: str) -> bool:
        """Tell whether a session that WikiArt refused may have ended, and sign in
        again next time if so. A new one that never worked is not what is wrong, and
        signing in for each refusal would soon use up what WikiArt allows."""
        if session != self._session:
            return True  # Another request replaced it already.
        if not self._worked and time.monotonic() - self._since < NEW_SECONDS:
            return False
        self._codes = self._session = None
        return True

    async def _new(self, codes: Codes, sign_in: SignIn) -> str:
        try:
            session = await sign_in(codes)
        except KeysRefusedError:
            self._codes, self._session = codes, None
            raise
        self._codes, self._session = codes, session
        self._worked, self._since = False, time.monotonic()
        return session
