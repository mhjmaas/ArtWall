"""The address of a TV, as a user enters it."""

from __future__ import annotations

import re

from artwall.core.codes import told
from artwall.core.form_input import problem, tidy_text

_NAME = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_ADDRESS = re.compile(rf"(?P<host>{_NAME}(?:\.{_NAME})*)(?::(?P<port>\d{{1,5}}))?")


def tidy_address(value: object) -> str:
    """Return the address in the form that is stored, or say what is wrong with it.

    It is a number or a name on the network. A port is only for a TV that is reached
    through another device, and for tests.
    """
    address = tidy_text(value).removeprefix("http://").removesuffix("/").lower()
    match = _ADDRESS.fullmatch(address)
    if not match or not 0 < int(match["port"] or 1) < 65536:
        raise problem(told("tv-address-not-accepted"))
    return address


def split_address(address: str) -> tuple[str, int | None]:
    """Return the host and the port, which is None for the TV's own."""
    host, _, port = address.partition(":")
    return host, int(port) if port else None
