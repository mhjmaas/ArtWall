"""Where a tool looks: a model hears only of what is switched on, whether it calls the
tools one at a time or in programs."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.engine import run_task
from artwall.curator.task import PLAIN, Task, ToolName, Ways
from support.scripted_model import Script, Turn
from support.wikiart_requests import give_keys

PROGRAMS = Ways(code=True, pictures=False)
TOOLS: tuple[ToolName, ...] = (
    "search_sources",
    "list_artist_works",
    "find_description",
)
WORDS = {"words": "Signac La Rochelle"}
BOTH_WAYS = pytest.mark.parametrize(
    "ways", [PLAIN, PROGRAMS], ids=["one at a time", "programs"]
)


def switch(client: TestClient, source: str, *, on: bool) -> None:
    response = client.put(f"/api/sources/{source}/enabled", json={"enabled": on})
    assert response.status_code == 200, response.text


def run(client: TestClient, *turns: Turn, ways: Ways = PLAIN) -> Script:
    """Run a task that is about no work, and brings no advice."""
    script = Script(list(turns))
    task = Task(name="Searching", goal="Search.", request="Go.", tools=TOOLS)
    library = client.app.state.curator.library  # type: ignore[attr-defined]
    asyncio.run(run_task(task, script.model(), ways, library))
    return script


def choices(script: Script, tool: str) -> Any:
    """Return what the model can give as where, or nothing."""
    where = script.parameters[tool]["properties"].get("where")
    return where and (where["enum"], where["default"])


def test_with_everything_on_each_tool_offers_what_it_can_do(client: TestClient) -> None:
    give_keys(client)

    script = run(client)

    assert choices(script, "search_sources") == (
        ["sources", "wikiart", "wikipedia"],
        "sources",
    )
    assert choices(script, "list_artist_works") == (["sources", "wikiart"], "sources")


def test_a_program_sees_the_same_choices(client: TestClient) -> None:
    give_keys(client)

    told = str(run(client, ways=PROGRAMS).instructions[0])

    assert "where: Literal['sources', 'wikiart', 'wikipedia'] = 'sources'" in told
    assert "where: Literal['sources', 'wikiart'] = 'sources'" in told


@BOTH_WAYS
def test_what_is_off_leaves_no_trace(client: TestClient, ways: Ways) -> None:
    switch(client, "wikipedia", on=False)
    search: Turn = [("search_sources", WORDS)]
    if ways.code:
        search = "await search_sources(words='Signac La Rochelle')"

    script = run(client, search, ways=ways)

    seen = f"{script.instructions}{script.parameters}{script.requests}".lower()
    assert "search_sources" in seen
    assert "la rochelle" in str(script.answers).lower()
    for hidden in ("wikiart", "wikipedia", "web", "where"):
        assert hidden not in seen.replace("only through the tools", "").replace(
            "reach files, the web", ""
        )


@BOTH_WAYS
def test_only_one_of_them_on_does_not_tell_of_the_other(
    client: TestClient, ways: Ways
) -> None:
    script = run(client, ways=ways)

    seen = f"{script.instructions}{script.parameters}"
    assert "wikipedia" in seen
    assert "wikiart" not in seen.lower()


def test_a_program_can_choose_where(client: TestClient) -> None:
    program = (
        "first = await search_sources(words='Signac La Rochelle')\n"
        "await search_sources(words='Signac La Rochelle', where='wikipedia')"
    )

    script = run(client, program, ways=PROGRAMS)

    assert script.retries == []
    [answer] = script.answers
    assert answer["sources"][0]["source"] == "Wikipedia"


def test_what_is_not_offered_is_refused_without_naming_what_is_off(
    client: TestClient,
) -> None:
    search: Turn = [("search_sources", {**WORDS, "where": "museums"})]

    some = run(client, search)
    switch(client, "wikipedia", on=False)
    none = run(client, search)

    assert some.answers == [
        {"problem": "Give one of these as where: sources, wikipedia."}
    ]
    assert none.answers == [{"problem": "Leave where out."}]


def test_the_spent_hour_of_wikiart_does_not_end_a_task_about_no_work(
    client: TestClient,
) -> None:
    give_keys(client)
    limits = {"per_minute": 6_000, "per_hour": 1}  # Checking the keys took it.
    assert client.put("/api/sources/wikiart", json=limits).status_code == 200

    script = run(
        client,
        [("search_sources", WORDS)],
        [("search_sources", {**WORDS, "where": "wikiart"})],
        [("search_sources", WORDS)],
    )

    first, spent, again = script.answers
    assert spent == {
        "problem": "WikiArt was asked as often as it allows in an hour. Go on without"
        " it."
    }
    assert again["sources"][1]["source"] == first["sources"][1]["source"]
