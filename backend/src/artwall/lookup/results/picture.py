"""Pictures of results, made again as small ones, so that nothing else comes along."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO

from fastapi.concurrency import run_in_threadpool
from PIL import Image

from artwall.core.codes import ToldError, told
from artwall.lookup.asking.client import SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.sources.source import Source
from artwall.thumbnails.store import render_webp

MAX_EDGE = 400
# A small file can hold a picture that takes gigabytes of memory.
MAX_PIXELS = 40_000_000
FORMATS = ("JPEG", "PNG", "WEBP", "GIF")


class UnusablePictureError(ToldError):
    """What a source has at a picture's address is no picture that can be shown."""


async def fetch_small_picture(
    source: Source,
    address: str,
    courtesy: Courtesy,
    *,
    priority: Priority = Priority.BY_HAND,
) -> bytes:
    """Return the picture at an address as a small WebP file, the kept one if any.

    Raises SourceError or UnusablePictureError. The Curator asks with its own
    priority, and waits for a busy source.
    """
    async with SourceClient(source, courtesy, priority=priority) as client:
        small = await client.kept(address, "webp")
        if small is None:
            small = await run_in_threadpool(_small, await client.fetch_picture(address))
            await client.keep(address, "webp", small)
    return small


def _small(content: bytes) -> bytes:
    with opened_picture(content) as image:
        return render_webp(image, MAX_EDGE)


@contextmanager
def opened_picture(content: bytes) -> Iterator[Image.Image]:
    """Open a picture from elsewhere, for as long as it is used. Raises
    UnusablePictureError when it is none, or one that is too large."""
    try:
        with Image.open(BytesIO(content), formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise UnusablePictureError(
                    told("result-picture-too-large"), "The picture is too large."
                )
            yield image
    except (
        OSError,
        EOFError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as error:
        raise UnusablePictureError(
            told("result-picture-unreadable"), "The picture could not be read."
        ) from error
