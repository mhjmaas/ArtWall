"""HTTP routes for the user's keys of WikiArt, which are checked by signing in."""

from __future__ import annotations

from dataclasses import replace
from typing import Annotated, Any

from fastapi import APIRouter, Body
from fastapi.concurrency import run_in_threadpool

from artwall.core.codes import ToldCode
from artwall.core.form_input import validated
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.exceptions import SourceError
from artwall.lookup.shown import public_source, store_problems
from artwall.lookup.sources.source import WIKIART_ID, Codes
from artwall.lookup.sources.store import SourceStore
from artwall.lookup.wikiart.client import WikiArtClient
from artwall.lookup.wikiart.schemas import CodesInput
from artwall.lookup.wikiart.sessions import KeysRefusedError


def create_wikiart_router(store: SourceStore, courtesy: Courtesy) -> APIRouter:
    """Build the routes for the keys."""
    router = APIRouter(prefix=f"/api/sources/{WIKIART_ID}/codes", tags=["wikiart"])

    @router.put("")
    async def check_codes(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Sign in with the keys. Those that work are stored in place of others, and
        WikiArt is switched on. Others change nothing."""
        given = validated(CodesInput, payload)
        codes = Codes(given.access_code, given.secret_code)
        with store_problems():
            stored = await run_in_threadpool(store.get, WIKIART_ID)
        result: str = "accepted"
        message: ToldCode | None = None
        try:
            async with WikiArtClient(replace(stored, codes=codes), courtesy) as client:
                await client.check(codes)
        except KeysRefusedError:
            result = "refused"
        except SourceError as error:
            result, message = "unknown", error.reason
        else:
            with store_problems():
                stored = await run_in_threadpool(
                    store.change,
                    WIKIART_ID,
                    lambda source: replace(source, codes=codes, enabled=True),
                )
        return {
            "result": result,
            "message": message,
            "source": public_source(stored),
        }

    @router.delete("")
    def remove_codes() -> dict[str, Any]:
        """Remove the keys, and switch WikiArt off, which needs them."""
        with store_problems():
            return public_source(
                store.change(
                    WIKIART_ID,
                    lambda source: replace(source, codes=None, enabled=False),
                )
            )

    return router
