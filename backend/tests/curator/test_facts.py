"""What the tools tell a task that brings no advice: plain facts, for any task."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.task import Task, Ways
from support.by_artist import (
    RIGHT,
    RIGHT_TITLE,
    WRONG_TITLE,
    give_sisleys,
    listed,
    listing,
    looking,
)
from support.client import wait_for_initial_scan
from support.curator_runs import artwork_id, mark_folders, only_sources
from support.fake_wikidata import open_wikidata
from support.paintings import brushwork
from support.scripted_model import Calls, Script

SEEING = Ways(code=False, pictures=True)


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    (root / "Seascapes").mkdir(parents=True)
    brushwork(RIGHT).save(root / "Seascapes" / f"{WRONG_TITLE}.jpg")
    return root


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """An app with Wikidata as its only source, which has the works by the artist."""
    with open_wikidata() as wikidata:
        give_sisleys(wikidata)
        here = replace(
            settings, wikidata_address=wikidata.base, commons_address=wikidata.base
        )
        with TestClient(create_app(here)) as test_client:
            wait_for_initial_scan(test_client)
            mark_folders(test_client, {"Seascapes": "art"})
            only_sources(test_client)
            on = {"enabled": True}
            test_client.put("/api/sources/wikidata/enabled", json=on)
            limits = {"per_minute": 6_000, "at_once": 3}
            changed = test_client.put("/api/sources/wikidata", json=limits)
            assert changed.status_code == 200, changed.text
            yield test_client


def test_a_task_about_no_work_gets_only_facts_from_every_tool(
    client: TestClient, curator: Curator
) -> None:
    """As a user could ask for in their own words."""
    winter = artwork_id(client, f"{WRONG_TITLE}.jpg")

    def describing(script: Script) -> Calls:
        return [("find_description", {"reference": listed(script)})]

    script = Script(
        [
            [("find_art", {"words": "Sisley"})],
            [("read_artwork", {"id": winter})],
            listing(like=winter),
            looking(winter),
            describing,
            [("search_sources", {"words": RIGHT_TITLE, "like": winter})],
            [("search_sources", {"words": RIGHT_TITLE})],
        ]
    )
    task = Task(
        name="Asked by the user",
        goal="Do what the user asks.",
        request="Who made this?",
        tools=(
            "find_art",
            "read_artwork",
            "look_at_picture",
            "search_sources",
            "list_artist_works",
            "find_description",
        ),
    )

    outcome = asyncio.run(run_task(task, script.model(), SEEING, curator.library))

    assert outcome.result == "Done"
    assert len(script.pictures) == 2
    found, read, works, _, _, texts, compared, plain = script.answers
    assert found["works"][0]["id"] == read["id"] == winter
    assert works["works"][0]["same_picture"] is True
    assert works["pictures"]["left"] > 0
    assert texts == {"texts": []}
    assert compared["sources"][0]["results"][0]["same_picture"] is True
    assert "closeness" not in plain["sources"][0]["results"][0]
    told = json.dumps(script.answers)
    assert '"next"' not in told
    assert "save" not in told
