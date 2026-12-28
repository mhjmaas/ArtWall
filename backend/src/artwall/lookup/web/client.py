"""Asking a website for one of its pages, which only ever leads to public addresses."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool
from pydantic import TypeAdapter, ValidationError

from artwall.core.codes import told
from artwall.lookup.asking.client import HTML_TYPE, MAX_ANSWER_BYTES, SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.exceptions import SourceError
from artwall.lookup.web.found import ReadPage
from artwall.lookup.web.pages import decoded, read_html
from artwall.lookup.web.sites import site_of, website

_PAGE = TypeAdapter(ReadPage)
_HTML = (HTML_TYPE, "application/xhtml+xml")


async def read_page(address: str, courtesy: Courtesy) -> ReadPage:
    """Return what a page says, the kept one if there is any. Raises SourceError."""
    kept_as = f"web page: {address}"
    async with SiteClient(
        website(site_of(address)), courtesy, priority=Priority.CURATOR
    ) as client:
        kept = await client.kept(kept_as, "json")
        if kept is not None:
            try:
                return _PAGE.validate_json(kept)
            except ValidationError:
                pass  # It is asked again.
        page = await client.read(address)
        await client.keep(kept_as, "json", _PAGE.dump_json(page))
    return page


class SiteClient(SourceClient):
    """Sends the requests for the pages of one website."""

    async def read(self, address: str) -> ReadPage:
        """Return what a page says now. Raises SourceError."""
        answer = await self._good(address, "page", HTML_TYPE, MAX_ANSWER_BYTES)
        if answer.media_type.partition(";")[0].strip().lower() not in _HTML:
            site = self._source.name
            raise SourceError(
                "address",
                told("page-is-something-else", site=site),
                f"{site} has something else there than a page.",
            )
        return await run_in_threadpool(
            lambda: read_html(
                decoded(answer.body, answer.media_type), answer.address or address
            )
        )
