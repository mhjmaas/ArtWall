"""Opening websites, and refusing what leads into the home network."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence

import httpx
import pytest

from artwall.lookup.asking.answer_body import RefusedAnswerError
from artwall.lookup.web.public_addresses import (
    NOT_PUBLIC,
    NOT_USUAL,
    PublicOnly,
    addresses_of,
    is_public,
)
from support.fake_websites import PUBLIC, Websites, html


@pytest.mark.parametrize(
    "address",
    [
        "93.184.215.14",
        "2606:2800:21f:cb07:6820:80da:af6b:8b2c",
        "64:ff9b::5db8:d70e",  # 93.184.215.14, on a network with only IPv6.
    ],
)
def test_addresses_on_the_internet_are_public(address: str) -> None:
    assert is_public(address)


@pytest.mark.parametrize(
    "address",
    [
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.20",
        "127.0.0.1",
        "0.0.0.0",
        "169.254.169.254",
        "100.64.0.1",
        "192.0.2.1",
        "198.18.0.1",
        "224.0.0.1",
        "240.0.0.1",
        "255.255.255.255",
        "::",
        "::1",
        "fe80::1",
        "fe80::1%en0",
        "fc00::1",
        "fd12:3456::1",
        "fec0::1",
        "ff02::1",
        "ff0e::1",
        "2001:db8::1",
        "::ffff:192.168.1.20",
        "::192.168.1.20",
        "64:ff9b::c0a8:114",
        "64:ff9b:1::1",
        "2002:c0a8:114::1",
        "2606:4700::5efe:c0a8:114",
        "not an address",
        "",
    ],
)
def test_private_local_and_reserved_addresses_are_not(address: str) -> None:
    assert not is_public(address)


def ask(websites: Websites, address: str) -> httpx.Response:
    async def asking() -> httpx.Response:
        async with httpx.AsyncClient(transport=websites.open()) as client:
            return await client.get(address)

    return asyncio.run(asking())


def test_a_website_is_asked_at_the_address_that_was_checked(
    websites: Websites,
) -> None:
    websites.names["artvee.com"] = ["2606:4700::1", PUBLIC]
    websites.sites["https://artvee.com/die-welle?size=2"] = html("Die Welle")

    answer = ask(websites, "https://artvee.com/die-welle?size=2")

    assert "Die Welle" in answer.text
    [request] = websites.requests
    assert str(request.url) == "https://[2606:4700::1]/die-welle?size=2"
    assert request.headers["host"] == "artvee.com"
    assert websites.looked_up == ["artvee.com"]


@pytest.mark.parametrize(
    "found",
    [
        ["192.168.1.1"],
        ["::1"],
        [PUBLIC, "10.0.0.1"],
        ["fd00::1", "2606:4700::1"],
        [],
    ],
    ids=["private", "local", "public and private", "IPv6", "none"],
)
def test_a_name_that_leads_home_is_refused(
    websites: Websites, found: Sequence[str]
) -> None:
    websites.names["sneaky.example"] = found
    with pytest.raises(RefusedAnswerError, match=NOT_PUBLIC):
        ask(websites, "http://sneaky.example/")
    assert websites.requests == []


@pytest.mark.parametrize(
    "address",
    ["http://artvee.com:8080/", "https://artvee.com:80/", "http://artvee.com:22/"],
)
def test_only_the_usual_ports_are_asked(websites: Websites, address: str) -> None:
    with pytest.raises(RefusedAnswerError, match=NOT_USUAL):
        ask(websites, address)
    assert websites.looked_up == []


@pytest.mark.parametrize(
    "host", ["127.0.0.1", "2130706433", "0x7f.1", "[::1]", "localhost"]
)
def test_every_way_to_write_this_computer_is_refused(host: str) -> None:
    """With the real way of looking names up, which needs no network for these."""

    class Nowhere(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            raise AssertionError("Nothing may be asked.")

    async def asking() -> None:
        transport = PublicOnly(addresses_of, Nowhere())
        async with httpx.AsyncClient(transport=transport) as client:
            await client.get(f"http://{host}/")

    with pytest.raises(RefusedAnswerError):
        asyncio.run(asking())


def test_another_address_of_a_name_is_tried_when_one_does_not_answer() -> None:
    asked: list[str] = []

    class OnlyIPv4(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            asked.append(request.url.host)
            if ":" in request.url.host:
                raise httpx.ConnectError("No route to host")
            return httpx.Response(200)

    async def both(host: str, port: int) -> list[str]:
        return ["2606:4700::1", PUBLIC]

    async def asking() -> int:
        transport = PublicOnly(both, OnlyIPv4())
        async with httpx.AsyncClient(transport=transport) as client:
            return (await client.get("https://artvee.com/")).status_code

    assert asyncio.run(asking()) == 200
    assert asked == ["2606:4700::1", PUBLIC]
