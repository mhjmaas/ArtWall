"""Keeping the servers of the tests from every other computer, so that no test asks a
real museum because it forgot to switch a source off."""

from __future__ import annotations

import errno
import ipaddress
import socket
from collections.abc import Callable
from typing import Any

WHY = "Tests reach no other computer"
_CONNECTING = ("connect", "connect_ex")


def _is_here(host: object) -> bool:
    """Tell whether an address or a name leads to this computer."""
    if host in (None, "", b"", "localhost", b"localhost"):
        return True
    try:
        return ipaddress.ip_address(str(host).partition("%")[0]).is_loopback
    except ValueError:
        return False


def refuse_others() -> None:
    """Have this process fail at once when it looks up or connects to another computer,
    until it ends."""
    look_up = socket.getaddrinfo

    def only_here(host: Any, *rest: Any, **named: Any) -> Any:
        try:
            ipaddress.ip_address(str(host).partition("%")[0])
        except ValueError:
            # Not even its name goes out.
            if not _is_here(host):
                raise socket.gaierror(socket.EAI_NONAME, f"{WHY}: {host}") from None
        return look_up(host, *rest, **named)

    socket.getaddrinfo = only_here
    for name in _CONNECTING:
        setattr(socket.socket, name, _only_here(getattr(socket.socket, name)))


def _only_here(connect: Callable[..., Any]) -> Callable[..., Any]:
    def checked(self: socket.socket, *given: Any) -> Any:
        address = given[-1]
        if self.family != socket.AF_UNIX and not _is_here(address[0]):
            raise OSError(errno.ENETUNREACH, f"{WHY}: {address[0]}")
        return connect(self, *given)

    return checked
