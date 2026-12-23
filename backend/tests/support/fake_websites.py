"""Websites with pages and pictures, without the web. Names are looked up here, and
the check of their addresses is the real one."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field

import httpx

from artwall.lookup.web.public_addresses import PublicOnly

PUBLIC = "93.184.215.14"


@dataclass
class Site:
    """What is at one address."""

    body: bytes = b""
    status: int = 200
    headers: dict[str, str] = field(default_factory=dict)
    seconds: float = 0


def html(body: str, title: str = "") -> Site:
    """Return a page."""
    page = f"<!doctype html><title>{title}</title><body>{body}</body>"
    return Site(page.encode(), headers={"Content-Type": "text/html; charset=utf-8"})


def leading_to(address: str) -> Site:
    """Return what sends whoever asks on to another address."""
    return Site(status=302, headers={"Location": address})


@dataclass
class Websites:
    """Answers by address, and remembers what was asked for."""

    sites: dict[str, Site] = field(default_factory=dict)
    names: dict[str, Sequence[str]] = field(default_factory=dict)
    """The addresses of names. Those of others are public."""
    requests: list[httpx.Request] = field(default_factory=list)
    looked_up: list[str] = field(default_factory=list)

    @property
    def asked(self) -> list[str]:
        """The addresses that were asked for, with the names of their hosts."""
        return [_address(one) for one in self.requests]

    def add_picture(self, address: str, content: bytes) -> None:
        """Hang a picture at an address."""
        self.sites[address] = Site(content, headers={"Content-Type": "image/jpeg"})

    def open(self) -> httpx.AsyncBaseTransport:
        """Return what opens them, in place of what opens the web."""
        return PublicOnly(self._resolve, _Pages(self))

    async def _resolve(self, host: str, port: int) -> Sequence[str]:
        self.looked_up.append(host)
        return self.names.get(host, [PUBLIC])


def _address(request: httpx.Request) -> str:
    host = request.headers["host"]
    return f"{request.url.scheme}://{host}{request.url.raw_path.decode('ascii')}"


class _Pages(httpx.AsyncBaseTransport):
    def __init__(self, websites: Websites) -> None:
        self._websites = websites

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        host = request.headers["host"]
        # The request goes to an address that was looked up, as a certificate of the
        # name.
        assert request.url.host in self._websites.names.get(host, [PUBLIC])
        assert request.extensions["sni_hostname"] == host
        self._websites.requests.append(request)
        site = self._websites.sites.get(_address(request), Site(status=404))
        await asyncio.sleep(site.seconds)
        return httpx.Response(
            site.status, headers=site.headers, stream=httpx.ByteStream(site.body)
        )
