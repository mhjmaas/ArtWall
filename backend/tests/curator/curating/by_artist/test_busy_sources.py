"""A source that is busy can ask for minutes, or an hour. It does not get so long when
Artwall asks it by itself, because the Curator needs what is left of its task."""

from __future__ import annotations

from types import ModuleType

import pytest
from fastapi.testclient import TestClient

from artwall.curator import workbench
from artwall.curator.curating.saving import asking_again
from support.asking_again import DOWN, SILENT_AGAIN, STILL_SILENT
from support.by_artist import searching_like
from support.curating import both_notes, curated, details, saving
from support.fake_source import NOTHING, Answer, InTurns, Museum, busy_for
from support.lookup_requests import add_museum
from support.scripted_model import Script

pytestmark = pytest.mark.usefixtures("nothing_to_go_by")


def test_a_source_that_keeps_artwall_waiting_leaves_time_to_save(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A busy source can ask for minutes, which the Curator otherwise waits for."""
    monkeypatch.setattr(workbench, "SECONDS_TO_DECIDE", 599.0)
    museum_only.answers["/search"] = InTurns([DOWN, busy_for(300)])
    scripts.append(Script([searching_like(winter), saving()]))

    curated(client, winter)

    assert details(client, winter)["artwalls_notes"] == [STILL_SILENT]


@pytest.mark.parametrize(
    ("module", "limit", "seconds"),
    [
        (asking_again, "SECONDS_FOR_ANSWER", 0.3),
        (workbench, "SECONDS_TO_DECIDE", 594.0),
    ],
)
def test_a_busy_source_leaves_time_to_ask_the_next(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    museum_only: Museum,
    monkeypatch: pytest.MonkeyPatch,
    module: ModuleType,
    limit: str,
    seconds: float,
) -> None:
    """It gets no more than its share of the time that is left, or two minutes."""
    monkeypatch.setattr(module, limit, seconds)
    add_museum(client, museum_only, name="Other museum", per_minute=6_000)
    museum_only.answers["/search"] = InTurns(
        [DOWN, DOWN, busy_for(300), Answer(NOTHING)]
    )
    script = Script([searching_like(winter), saving()])
    scripts.append(script)

    curated(client, winter)

    assert script.answers[1]["changed"] == [
        "Artwall asked Other museum again, now with an answer, but nothing new.",
        SILENT_AGAIN,
    ]
    assert both_notes(client, winter) == ("Nothing clear.", [STILL_SILENT])
