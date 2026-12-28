"""Reading what a source sends, compressed or not, without taking in too much."""

from __future__ import annotations

import zlib
from collections.abc import AsyncIterator
from typing import Literal

import httpx

UNCOMPRESSED = "identity"
GZIP = "gzip"
_GZIP_FORMAT = 16 + zlib.MAX_WBITS
"""How zlib is told to expect the header and the checksum of gzip."""


Fault = Literal[
    "too-much",
    "compressed",
    "damaged",
    "leads-nowhere",
    "sends-key-on",
    "redirects",
    "not-usual",
    "not-public",
]


class RefusedAnswerError(Exception):
    """An answer that Artwall does not take. The message follows the host's name."""

    def __init__(self, fault: Fault, message: str) -> None:
        super().__init__(message)
        self.fault: Fault = fault


async def read_body(response: httpx.Response, max_bytes: int) -> bytes:
    """Read an answer, and stop as soon as it is too large.

    A compressed answer is unpacked only when it was asked for, and its limit is for
    what comes out, because a small one could become a huge one.
    """
    encoding = response.headers.get("content-encoding", UNCOMPRESSED).strip().lower()
    chunks = response.aiter_raw()
    if encoding == UNCOMPRESSED:
        return await _read_plain(chunks, max_bytes)
    if encoding == GZIP and response.request.headers["accept-encoding"] == GZIP:
        return await _read_gzip(chunks, max_bytes)
    raise RefusedAnswerError(
        "compressed", "sent a compressed answer, which was not asked for."
    )


async def _read_plain(chunks: AsyncIterator[bytes], max_bytes: int) -> bytes:
    body = bytearray()
    async for chunk in chunks:
        body += chunk
        _check_size(len(body), max_bytes)
    return bytes(body)


async def _read_gzip(chunks: AsyncIterator[bytes], max_bytes: int) -> bytes:
    unpacker = zlib.decompressobj(_GZIP_FORMAT)
    body = bytearray()
    received = 0
    async for chunk in chunks:
        # What comes in counts as well: it could go on without anything coming out.
        received += len(chunk)
        _check_size(received, max_bytes)
        try:
            # One byte more than fits is enough to know that it is too large.
            body += unpacker.decompress(chunk, max_bytes + 1 - len(body))
        except zlib.error:
            raise _damaged() from None
        _check_size(len(body), max_bytes)
    # A busy source may send nothing at all, and its status still counts.
    if received and (not unpacker.eof or unpacker.unused_data):
        raise _damaged()
    return bytes(body)


def _check_size(size: int, max_bytes: int) -> None:
    if size > max_bytes:
        raise RefusedAnswerError("too-much", "sent too much at once.")


def _damaged() -> RefusedAnswerError:
    return RefusedAnswerError("damaged", "sent a compressed answer that is damaged.")
