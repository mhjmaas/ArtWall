"""Searching the sources for the title that the web gave a work.

A museum has the record of a work, with its date, style, and tags, while a web page
tells only what it says. So once the Curator has named a work from the web, Artwall
searches the sources that are on with that title, and compares their pictures with the
user's work, as search_sources does. A result that shows the same picture is the same
work.
"""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool

from artwall.artworks.search_text import name_key
from artwall.core.codes import told
from artwall.curator.tools.compared import users_work
from artwall.curator.tools.searching import FoundAnswer, answer_of, ask_each
from artwall.curator.unanswered import SECONDS_FOR_ANSWER
from artwall.curator.workbench import Workbench


async def search_named_title(workbench: Workbench, title: str) -> FoundAnswer | None:
    """Search the sources that are on for a title, unless they were searched for it, and
    compare their pictures with the work of the task. Nothing when there is nothing to
    search or to compare with, or no time left for the model to decide."""
    if not name_key(title):
        return None
    in_use = await run_in_threadpool(workbench.in_use)
    order = workbench.order
    left = [one for one in in_use.first if not order.was_searched_for(one, title)]
    if not left or not workbench.seconds_to_spare():
        return None
    users = await users_work(workbench, None)
    if users is None:
        return None
    workbench.doing(told("searching-sources", words=title))
    asked = await ask_each(workbench, left, title, users, SECONDS_FOR_ANSWER)
    return answer_of(workbench, asked, title)
