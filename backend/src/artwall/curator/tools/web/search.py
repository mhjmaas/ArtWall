"""The tool that searches the web for a work that no source has.

The model never gives an address: it names what was found by its reference, to read a
page (reading.py) or to say what a work is (curating/web_naming.py).
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence

from fastapi.concurrency import run_in_threadpool
from pydantic_ai import RunContext

from artwall.core.codes import told
from artwall.curator.exceptions import ToolProblemError
from artwall.curator.situations import Situation
from artwall.curator.steps import Step, Why, web_not_searched, why_of
from artwall.curator.tools.answers import Answer
from artwall.curator.tools.compared import (
    Like,
    Users,
    how_close,
    users_work,
)
from artwall.curator.tools.web.pictures import (
    Group,
    compare_pictures,
    recognized_on,
)
from artwall.curator.tools.words import Words, usable
from artwall.curator.web_task import Lead
from artwall.curator.workbench import Workbench
from artwall.lookup.search import SourceResult
from artwall.lookup.web.exceptions import (
    MonthSpentError,
    ServiceError,
    SwitchedOffError,
    WebSearchError,
)
from artwall.lookup.web.found import Found, WebPage
from artwall.lookup.web.sites import site_of, website

MAX_LEADS = 10
NO_TIME = Why(told("no-time-for-web"), "There was no time left to wait for an answer.")


async def search_web(
    ctx: RunContext[Workbench], words: Words, like: Like = None
) -> Answer:
    """Search the web for a work that no source has.

    Each lead is a page or a picture, and no match yet. It has a reference, by which
    other tools know it. Artwall compares its picture with that of the user's work: one
    with same_picture shows the same work.
    """
    workbench = ctx.deps
    words = usable(words, web_not_searched)
    workbench.order.check("web", await run_in_threadpool(workbench.in_use))
    users = await users_work(workbench, like, web_not_searched)
    workbench.doing(told("searching-web", words=words))
    web = workbench.web
    try:
        web.tried = True
        web.note_words(words)
        async with asyncio.timeout(workbench.seconds_to_spare()):
            found = await workbench.library.web.search(words, web)
    except ServiceError as error:
        # It goes on without the web, and the notes name the service.
        web.silent = await run_in_threadpool(workbench.library.web.service_name)
        raise ToolProblemError(web_not_searched, why_of(error), "no web") from error
    except TimeoutError as error:
        # The task has no more time, which says nothing about the service.
        raise ToolProblemError(web_not_searched, NO_TIME, "no web") from error
    except WebSearchError as error:
        if isinstance(error, SwitchedOffError | MonthSpentError):
            web.tried = web.searched
        raise ToolProblemError(web_not_searched, why_of(error)) from error
    web.searched, web.silent = True, ""
    leads, groups = await _leads(workbench, found, words, users)
    answer: dict[str, object] = {
        "leads": [
            _shown(lead, group) for lead, group in zip(leads, groups, strict=True)
        ],
        "searches_left": await run_in_threadpool(_searches_left, workbench),
    }
    sites = [
        lead.site
        for lead, group in zip(leads, groups, strict=True)
        if group.best and group.best[1].same
    ]
    steps = [Step(told("web-searched", words=words), f"Searched the web for “{words}”")]
    if sites:
        steps.append(recognized_on(list(dict.fromkeys(sites))))
    situation = _situation(leads, groups)
    recognized = any(one == workbench.artwork_id for one, _ in workbench.recognized)
    if web.words_with_artist and not recognized and answer["searches_left"]:
        situation = "web without artist"
        answer |= {"artist": web.artist, "words_with_artist": web.words_with_artist}
    return Answer(answer, tuple(steps), situations=(situation,))


async def _leads(
    workbench: Workbench, found: Found, words: str, users: Users | None
) -> tuple[list[Lead], list[Group]]:
    """Return the leads that the model gets, those with the same picture first, each
    with its pictures. It can name each from now on."""
    pages = [
        (page, Group(site_of(page.address), page.pictures)) for page in found.pages
    ]
    loose = [(None, Group(site_of(one.address), (one,))) for one in found.pictures]
    every: list[tuple[WebPage | None, Group]] = [*loose, *pages]
    if users is not None:
        await compare_pictures(workbench, [group for _, group in every], words, users)
    # The pages tell more, so a picture without one comes after them.
    ordered = sorted([*pages, *loose], key=lambda one: not _shows_it(one[1]))
    chosen = ordered[:MAX_LEADS]
    leads = [
        _remembered(workbench, page, group, users[0].id if users else None, words)
        for page, group in chosen
    ]
    return leads, [group for _, group in chosen]


def _shows_it(group: Group) -> bool:
    return group.best is not None and group.best[1].same


def _remembered(
    workbench: Workbench,
    page: WebPage | None,
    group: Group,
    artwork_id: str | None,
    words: str,
) -> Lead:
    """Give a lead a reference, by which the model reads it and looks at its picture."""
    first = group.pictures[0] if group.pictures else None
    picture = group.best[0] if group.best else first
    title = page.title if page else picture.caption if picture else ""
    result = SourceResult(
        title=title or None,
        artist=None,
        year=None,
        style=None,
        description=None,
        tags=(),
        picture=picture.address if picture else None,
        link=page.address if page else None,
    )
    [reference] = workbench.library.recent.remember(website(group.site), [result])
    lead = Lead(reference, group.site, title, result.picture, page, artwork_id, words)
    workbench.references.add(reference)
    workbench.web.leads[reference] = lead
    return lead


def _shown(lead: Lead, group: Group) -> dict[str, object]:
    shown: dict[str, object] = {
        "reference": lead.reference,
        "title": lead.title or None,
        "site": lead.site,
        "snippet": lead.page.snippet if lead.page else "",
        "can_read": lead.page is not None,
        "has_picture": lead.picture is not None,
    }
    return shown | how_close(group.best[1]) if group.best else shown


def _situation(leads: Sequence[Lead], groups: Sequence[Group]) -> Situation:
    if not leads:
        return "no leads"
    recognized = [
        lead for lead, group in zip(leads, groups, strict=True) if _shows_it(group)
    ]
    if recognized and all(lead.page is None for lead in recognized):
        return "no page"
    return "leads"


def _searches_left(workbench: Workbench) -> int:
    web = workbench.library.web
    settings = web.settings.get()
    left = max(0, settings.per_work - workbench.web.searches)
    in_month = web.count.left(settings.engine, settings.per_month)
    return left if in_month is None else min(left, in_month)
