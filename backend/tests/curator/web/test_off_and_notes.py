"""What the Curator knows of web search while it is off or used up, and what it tells
the user when it could not be used."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.choices import chosen
from artwall.curator.curating.advice import ADVICE
from artwall.curator.curating.goal import WEB as WEB_GOAL
from support.curating import curated, details, saving
from support.fake_tavily import Tavily
from support.queue_requests import queue_status
from support.scripted_model import Script
from support.web_curating import SEARCH_SOURCES, searching_web
from support.web_requests import WEB, limit, web_search

WEB_TOOLS = {"search_web", "read_web_page", "name_web_work"}
SPENT = (
    "Nothing clear. The web searches for this month were used up, so this work is worth"
    " curating again."
)


def task_of(
    client: TestClient, scripts: list[Script], work: str, *parts: Any
) -> tuple[Any, ...]:
    """Curate a work without a match, and return all that the model got to know."""
    script = Script([SEARCH_SOURCES, saving(), saving()])
    scripts.append(script)
    curated(client, work, chosen(parts, again=False)) if parts else curated(
        client, work
    )
    asked = str([part.content for part in script.requests[0][0].parts])
    # Without what is stored about the work, which the task before changed.
    changed = r'"work": .+?"notes": (null|".*?")}, "may_change": \[.*?\]'
    asked, left_out = re.subn(changed, "", asked)
    assert left_out == 1
    return script.instructions[0], asked, script.parameters, script.answers


def test_while_it_is_off_the_curator_does_not_know_that_it_exists(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    with_it = task_of(client, scripts, welle)
    client.put(f"{WEB}/enabled", json={"enabled": False})
    switched_off = task_of(client, scripts, welle)
    client.delete(f"{WEB}/connection")
    never_set_up = task_of(client, scripts, welle)

    assert with_it[2].keys() - never_set_up[2].keys() == WEB_TOOLS
    assert switched_off[:3] == never_set_up[:3]
    # The rules of every task have always had this sentence.
    rule = "there is no other way to reach files, the web, or the computer"
    told = json.dumps(never_set_up)
    assert rule in told
    assert "web" not in told.replace(rule, "").lower().replace("webp", "")
    # And the rest is as it is with web search on, but for what it adds.
    assert WEB_GOAL in with_it[0]
    assert with_it[0].replace(WEB_GOAL, "") == never_set_up[0]
    assert with_it[1] == never_set_up[1]
    assert {k: v for k, v in with_it[2].items() if k not in WEB_TOOLS} == (
        never_set_up[2]
    )
    assert tavily.searches == []


def test_the_same_holds_once_the_month_is_used_up(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    client.app.state.curator.library.web.count.nothing_left("tavily")  # type: ignore[attr-defined]
    spent = task_of(client, scripts, welle)
    client.delete(f"{WEB}/connection")
    assert spent == task_of(client, scripts, welle)


def test_a_task_without_the_details_never_hears_of_it(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    with_it = task_of(client, scripts, welle, "style", "tags")
    client.delete(f"{WEB}/connection")
    assert with_it[:3] == task_of(client, scripts, welle, "style", "tags")[:3]


def test_a_work_is_not_given_up_before_the_web_was_searched(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script([SEARCH_SOURCES, saving(), searching_web(welle), saving()])
    scripts.append(script)
    curated(client, welle)
    assert "did not search the web yet" in script.answers[1]["problem"]
    assert "saved" in script.answers[3]


def test_it_is_asked_only_once(
    client: TestClient, scripts: list[Script], welle: str
) -> None:
    script = Script([SEARCH_SOURCES, saving(style=None), saving()])
    scripts.append(script)
    curated(client, welle)
    # With all that is missing at once.
    assert "did not search the web" in script.answers[1]["problem"]
    assert "no style" in script.answers[1]["problem"]
    assert "saved" in script.answers[2]


def test_a_work_without_a_search_because_they_are_used_up_says_so(
    client: TestClient, scripts: list[Script], welle: str, tavily: Tavily
) -> None:
    client.app.state.curator.library.web.count.nothing_left("tavily")  # type: ignore[attr-defined]
    scripts.append(Script([SEARCH_SOURCES, saving()]))
    curated(client, welle)
    assert details(client, welle)["curators_notes"] == SPENT

    client.app.state.curator.library.web.count.try_again("tavily")  # type: ignore[attr-defined]
    tavily.status = 432
    script = Script([SEARCH_SOURCES, searching_web(welle), saving()])
    scripts.append(script)
    curated(client, welle)
    assert script.answers[1]["problem"].startswith("The web searches for this month")
    assert details(client, welle)["curators_notes"] == SPENT


@pytest.mark.parametrize("refuses", [True, False], ids=["a refused key", "silent"])
def test_a_service_without_an_answer_is_named_in_the_notes(
    client: TestClient,
    scripts: list[Script],
    welle: str,
    tavily: Tavily,
    refuses: bool,
) -> None:
    tavily.refuses, tavily.status = refuses, 500
    script = Script([SEARCH_SOURCES, searching_web(welle), saving()])
    scripts.append(script)
    curated(client, welle)
    assert script.answers[1]["next"] == ADVICE["no web"]
    assert "go-on-without-web" not in str(details(client, welle)["curator_steps"])
    assert details(client, welle)["curators_notes"] == (
        "Nothing clear. Tavily did not answer, so this work is worth curating again."
    )
    assert web_search(client)["key_refused"] is refuses


def test_the_queue_tells_until_when_they_are_used_up(
    client: TestClient, tavily: Tavily
) -> None:
    assert queue_status(client)["web_spent_until"] is None
    client.app.state.curator.library.web.count.nothing_left("tavily")  # type: ignore[attr-defined]
    until = queue_status(client)["web_spent_until"]
    assert until == web_search(client)["starts_again"]
    limit(client, per_month=901)
    assert queue_status(client)["web_spent_until"] is None
