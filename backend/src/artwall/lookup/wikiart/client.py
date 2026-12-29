"""Asking WikiArt, as other sources are asked, but signed in with the user's keys."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import urlencode

from artwall.core.codes import told
from artwall.lookup.asking.client import (
    MAX_ANSWER_BYTES,
    Answered,
    SourceClient,
)
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.etiquette import etiquette_of, limits_of
from artwall.lookup.asking.failing import TEMPORARY_STATUSES
from artwall.lookup.asking.pace import Priority
from artwall.lookup.exceptions import SourceBusyError, SourceError, SourceSpentError
from artwall.lookup.sources.source import Codes, Source
from artwall.lookup.sources.stored_key import StoredKey
from artwall.lookup.wikiart.hours import HourSpentError
from artwall.lookup.wikiart.sessions import KeysRefusedError

SIGN_IN = "sign-in"
PICTURE = "picture"
LIMIT_REACHED = "free api limit exceeded"
"""How WikiArt says so, with error 500 to every request, also to sign in."""


class WikiArtClient(SourceClient):
    """Sends requests to WikiArt with a session, which all of them share.

    An answer is kept by its address without the session, and without the keys and
    the session if WikiArt repeats them.
    """

    def __init__(
        self,
        source: Source,
        courtesy: Courtesy,
        *,
        priority: Priority = Priority.BY_HAND,
        fresh: bool = False,
    ) -> None:
        super().__init__(source, courtesy, priority=priority, fresh=fresh)
        self._keep_out(None)

    async def check(self, codes: Codes) -> None:
        """Sign in with keys, to know whether they work. Raises KeysRefusedError, or
        SourceError when WikiArt does not tell."""
        await self._courtesy.sessions.check(codes, self._sign_in)

    async def try_again(self) -> None:
        """Find out whether WikiArt answers again since it said that its limit is
        reached, with one small request. While it does not answer at all, nobody knows.
        What else is wrong with it, those that ask for something hear."""
        hours, codes = self._courtesy.hours, self._source.codes
        try:
            if codes is not None:
                await self.check(codes)
        except SourceSpentError:
            return
        except KeysRefusedError:
            pass
        except SourceError as error:
            if error.temporary:
                await asyncio.to_thread(hours.limit_reached)
                return
        await asyncio.to_thread(hours.answered)

    async def _load_json(self, address: str, label: str) -> bytes:
        sessions = self._courtesy.sessions
        while True:
            session = await self._session()
            try:
                body = await self._load_signed(address, label, session)
            except SourceError as error:
                if error.part != "key":
                    raise
                # The session may have ended, which WikiArt does not announce.
                if not sessions.ended(session):
                    raise SourceError(
                        "address",
                        told("source-refuses", source=self._source.name),
                        "WikiArt refused to answer. Try again later.",
                    ) from None
            else:
                sessions.worked(session)
                return body

    async def _load_signed(self, address: str, label: str, session: str) -> bytes:
        signed = f"{address}&{urlencode({'authSessionKey': session})}"
        return await super()._load_json(signed, label)

    async def _session(self) -> str:
        """Return the session that all requests share, or sign in for it."""
        if self._source.codes is None:
            raise SourceError(
                "key",
                told("wikiart-keys-missing"),
                "WikiArt needs your free keys. Add them under Metadata sources.",
            )
        while True:
            try:
                session = await self._courtesy.sessions.get(
                    self._source.codes, self._sign_in
                )
            except KeysRefusedError:
                raise SourceError(
                    "key",
                    told("wikiart-keys-refused"),
                    "WikiArt does not accept your keys. Copy them again under"
                    " Metadata sources.",
                ) from None
            except SourceBusyError as busy:
                if self._priority is Priority.BY_HAND or isinstance(
                    busy, SourceSpentError
                ):
                    raise
                # Not while signing in, for which a user may wait too.
                await asyncio.sleep(busy.seconds)
                continue
            self._keep_out(session)
            return session

    async def _sign_in(self, codes: Codes) -> str:
        """Return a new session. What WikiArt answers to wrong keys has the keys, so
        nothing of it goes on."""
        query = urlencode({"accessCode": codes.access, "secretCode": codes.secret})
        address = f"{self._courtesy.wikiart}/en/Api/2/login?{query}"
        asking = WikiArtClient(self._source, self._courtesy)
        async with asking:
            try:
                answered = await asking._answered(
                    address, SIGN_IN, "application/json", MAX_ANSWER_BYTES
                )
            except SourceBusyError:
                raise
            except SourceError as error:
                raise _not_signed_in(temporary=error.temporary) from None
        session = _read(answered).get("SessionKey")
        if answered.status == 200 and isinstance(session, str) and session:
            return session
        # WikiArt answers with error 500 to wrong keys as well as to its own faults.
        if _problem(answered).startswith("Invalid Api/Secret"):
            raise KeysRefusedError
        # Another status, such as that of a firewall, is a refusal.
        raise _not_signed_in(temporary=answered.status in TEMPORARY_STATUSES)

    async def _answered(
        self, address: str, label: str, media_type: str, max_bytes: int
    ) -> Answered:
        answered = await super()._answered(address, label, media_type, max_bytes)
        if label == PICTURE:
            return answered  # From another server.
        hours = self._courtesy.hours
        if _problem(answered).casefold().startswith(LIMIT_REACHED):
            again_at = await asyncio.to_thread(
                hours.limit_reached, signing_in=label == SIGN_IN
            )
            raise SourceSpentError(self._source.name, again_at)
        await asyncio.to_thread(hours.answered)
        return answered

    async def _count(self, label: str) -> None:
        hours, source = self._courtesy.hours, self._source
        per_hour = limits_of(source).per_hour or etiquette_of(source.id).limits.per_hour
        assert per_hour is not None  # WikiArt always has a limit for the hour.
        try:
            if label == SIGN_IN:
                await asyncio.to_thread(hours.sign_in, per_hour)
            elif label != PICTURE:
                # Pictures come from other servers, which only have a pace.
                await asyncio.to_thread(hours.request, per_hour, self._priority)
        except HourSpentError as spent:
            raise SourceSpentError(
                source.name, spent.again_at, checking_keys=label == SIGN_IN
            ) from None

    def _keep_out(self, session: str | None) -> None:
        codes = self._source.codes
        self._key = StoredKey(*((codes.access, codes.secret) if codes else ()), session)


def _read(answered: Answered) -> dict[str, object]:
    """Return the object in an answer, or an empty one when it has none."""
    try:
        answer = json.loads(answered.body)
    except (ValueError, RecursionError):
        return {}
    return answer if isinstance(answer, dict) else {}


def _problem(answered: Answered) -> str:
    """Return what WikiArt says is wrong, or nothing when it answers."""
    if answered.status == 200:
        return ""
    problem = _read(answered).get("Exception")
    return str(problem.get("Message")) if isinstance(problem, dict) else ""


def _not_signed_in(*, temporary: bool) -> SourceError:
    return SourceError(
        "address",
        told("source-unreachable", source="WikiArt"),
        "WikiArt could not be reached. Try again later.",
        temporary=temporary,
    )
