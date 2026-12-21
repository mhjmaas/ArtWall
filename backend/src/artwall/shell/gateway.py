"""Artwall as an app of Home Assistant, whose gateway passes on every request.

Home Assistant asks for a login, and then serves Artwall under a prefix. So only its
gateway may reach Artwall's port, because other apps are on the same network and
could pass by the login there. And only the gateway is believed about the prefix.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qsl

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from artwall.core.addresses import from_address

HEALTH_PATH = "/api/health"
_PREFIX = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]+")
_IN_SCOPE = "artwall.prefix"
_THIS_COMPUTER = ("127.0.0.1", "::1")


def prefix_of(scope: Mapping[str, Any]) -> str:
    """Return what comes before every address of Artwall, for this request."""
    prefix: str = scope.get(_IN_SCOPE, "")
    return prefix


def _unpacked(query: bytes) -> bytes:
    """Return the query that the page asked for.

    Home Assistant refuses one that looks like an attack to it, such as a search for
    "concat (1962)", so frontend/src/lib/navigation/prefix.ts packs it.
    """
    match parse_qsl(query.decode("latin-1")):
        case [("packed", packed)]:
            return from_address(packed).encode()
        case _:
            return query


class OnlyThroughGateway:
    """Refuse who does not come through the gateway, and note its prefix.

    The direct port is one that a user switched on, knowing that it has no login. It
    is told apart by the port that Artwall itself was reached at, which no request can
    make up.
    """

    def __init__(self, app: ASGIApp, gateway: str, direct_port: int | None) -> None:
        self._app = app
        self._gateway = gateway
        self._direct_port = direct_port

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan" or self._is_direct(scope):
            await self._app(scope, receive, send)
            return
        address = scope["client"][0] if scope.get("client") else None
        if address != self._gateway:
            # The container looks after its own health.
            if address in _THIS_COMPUTER and scope["path"] == HEALTH_PATH:
                await self._app(scope, receive, send)
                return
            refusal = PlainTextResponse("Open Artwall in Home Assistant.", 403)
            await refusal(scope, receive, send)
            return
        prefix = Headers(scope=scope).get("x-ingress-path", "")
        if prefix and not _PREFIX.fullmatch(prefix):
            refusal = PlainTextResponse(
                "This prefix is not one that Artwall knows", 400
            )
            await refusal(scope, receive, send)
            return
        query = _unpacked(scope["query_string"])
        await self._app(
            {**scope, _IN_SCOPE: prefix, "query_string": query}, receive, send
        )

    def _is_direct(self, scope: Scope) -> bool:
        server = scope.get("server")
        return (
            self._direct_port is not None
            and server is not None
            and server[1] == self._direct_port
        )
