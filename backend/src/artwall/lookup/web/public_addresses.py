"""Opening websites, and nothing in the home network.

A page from the web can name any address, also one of a router or of a server at home.
So before every request, also after a redirect, the name is looked up here, and the
request goes to the address that was checked and to no other: looking the name up twice
could give two answers.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Awaitable, Callable, Sequence
from ipaddress import IPv4Address, IPv6Address, IPv6Network, ip_address

import httpx

from artwall.lookup.asking.answer_body import RefusedAnswerError

Resolve = Callable[[str, int], Awaitable[Sequence[str]]]
"""Returns the addresses of a name, for a port."""

USUAL_PORTS = {"http": 80, "https": 443}
NOT_USUAL = "is not at a usual address of a website."
NOT_PUBLIC = "leads to an address that is not public."

_NAT64 = IPv6Network("64:ff9b::/96")
_ISATAP = (b"\x00\x00\x5e\xfe", b"\x02\x00\x5e\xfe")
"""The middle of an IPv6 address that ends with an IPv4 address inside a site."""


async def addresses_of(host: str, port: int) -> list[str]:
    """Return the addresses of a name, in the order in which to try them. Raises
    OSError when there are none."""
    found = await asyncio.get_running_loop().getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    )
    return list(dict.fromkeys(str(address[0]) for *_, address in found))


def is_public(address: str) -> bool:
    """Tell whether an address is on the internet, rather than private, local, or
    reserved. An IPv6 address can hold an IPv4 one, which then counts as well."""
    try:
        found = ip_address(address)
    except ValueError:
        return False
    if isinstance(found, IPv6Address):
        if found in _NAT64:
            return _is_global(IPv4Address(found.packed[12:]))
        inside = [found.ipv4_mapped, found.sixtofour]
        if found.packed[8:12] in _ISATAP:
            inside.append(IPv4Address(found.packed[12:]))
        if any(one is not None and not _is_global(one) for one in inside):
            return False
    return _is_global(found)


def _is_global(address: IPv4Address | IPv6Address) -> bool:
    # Python counts these among the global addresses.
    site_local = isinstance(address, IPv6Address) and address.is_site_local
    return address.is_global and not (
        address.is_multicast or address.is_reserved or site_local
    )


class PublicOnly(httpx.AsyncBaseTransport):
    """Sends requests to websites at public addresses, and refuses all others."""

    def __init__(
        self,
        resolve: Resolve = addresses_of,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        """Take what looks names up and what sends the requests, for tests."""
        self._resolve = resolve
        # No connection is used again: sites at one address have certificates of
        # their own, which are checked only when a connection is made.
        self._transport = transport or httpx.AsyncHTTPTransport(
            limits=httpx.Limits(max_keepalive_connections=0)
        )

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        """Send a request to the address that was checked. Raises
        RefusedAnswerError."""
        url = request.url
        if url.scheme not in USUAL_PORTS or url.port is not None:
            raise RefusedAnswerError("not-usual", NOT_USUAL)
        host = url.raw_host.decode("ascii")
        addresses = await self._resolve(host, USUAL_PORTS[url.scheme])
        if not addresses or not all(map(is_public, addresses)):
            raise RefusedAnswerError("not-public", NOT_PUBLIC)
        *others, last = addresses
        for address in others:
            try:
                return await self._send(request, host, address)
            except httpx.ConnectError:
                continue  # Such as an IPv6 address where only IPv4 works.
        return await self._send(request, host, last)

    async def _send(
        self, request: httpx.Request, host: str, address: str
    ) -> httpx.Response:
        # The Host header stays, and the certificate has to be of the name.
        return await self._transport.handle_async_request(
            httpx.Request(
                request.method,
                request.url.copy_with(host=address),
                headers=request.headers,
                stream=request.stream,
                extensions={**request.extensions, "sni_hostname": host},
            )
        )

    async def aclose(self) -> None:
        """Close the connections."""
        await self._transport.aclose()
