"""Telling whether a title from the web is surely that of the user's work.

That Artwall recognized the work proves the picture and not the title: a page can show
other works too, and its own title is often not that of the work.
"""

from __future__ import annotations

from collections.abc import Iterable

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.work_texts import texts_of, with_texts
from artwall.core.codes import ToldCode, told
from artwall.curator.curating.matching.titles import has_same_title
from artwall.curator.curating.texts import MAX_SOURCE_NAME
from artwall.curator.workbench import Workbench
from artwall.lookup.results.found_text import shortened
from artwall.lookup.web.found import ReadPage
from artwall.lookup.web.sites import same_site, site_of
from artwall.lookup.web.words import has_all_words, says


def why_title_not_proven(
    workbench: Workbench, record: ArtworkRecord, reference: str
) -> tuple[ToldCode, ...]:
    """Return what the notes tell about a match from the web in whose picture Artwall
    recognized the work, when nothing proves its title. Nothing for any other match. It
    looks again, because the task can have found more since it named the work."""
    named = workbench.web.named.get(reference)
    if (
        named is None
        or named.proven
        or is_proven(workbench, record, named.title, named.page)
    ):
        return ()
    site = shortened(site_of(named.page.address), MAX_SOURCE_NAME)
    return (told("title-of-one-website", site=site),)


def is_proven(
    workbench: Workbench, record: ArtworkRecord, title: str, page: ReadPage
) -> bool:
    """Tell whether a title is surely that of the work, which Artwall recognized: it is
    what the page says about the picture, or the file has it, or another website."""
    if any(
        one.on_page
        and (record.id, one.address) in workbench.recognized
        and says(one.caption, title)
        for one in page.pictures
    ):
        return True
    if has_same_title(_as_the_file_has_it(record), [title], None):
        return True
    site = site_of(page.address)
    return any(
        not same_site(other, site) and has_all_words(said, title)
        for other, said in _said_by_websites(workbench, record.id)
    )


def _as_the_file_has_it(record: ArtworkRecord) -> ArtworkRecord:
    """Return a work without the titles, in any language, that came from somewhere else
    before, which would only confirm themselves."""
    own = {
        language: one
        for language, one in texts_of(record, "title").items()
        if one.origin.type in ("file", "user")
    }
    return with_texts(record, "title", own)


def _said_by_websites(
    workbench: Workbench, artwork_id: str
) -> Iterable[tuple[str, str]]:
    """Return the names of the websites whose pages show the work, with all that each
    page says. One that was read counts for where it is in the end, because an old
    address can lead to the same page."""
    web = workbench.web
    for lead in web.leads.values():
        if lead.page is None:
            continue
        read = web.read.get(lead.page.address)
        pictures = read.pictures if read else lead.page.pictures
        if any((artwork_id, one.address) in workbench.recognized for one in pictures):
            text = read.text if read else lead.page.text
            captions = (one.caption for one in pictures if one.on_page)
            said = (lead.page.title, lead.page.snippet, text or "", *captions)
            site = site_of(read.address) if read else lead.site
            yield site, " ".join(said)
