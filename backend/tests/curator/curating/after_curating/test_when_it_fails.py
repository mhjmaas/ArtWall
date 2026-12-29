"""Whatever goes wrong with translating what a curated work lacks, it stays curated,
with its notes and its match, and the queue goes on."""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from artwall.catalog.translating.by_curator import CuratorsTranslations
from support.after_curating import curate, curating, is_curated
from support.busy_catalog import busy_for
from support.curating import choosing_each
from support.curating_in_dutch import SIGNAC
from support.curator_runs import artwork_id
from support.language_requests import speak
from support.queue_requests import queue_status, queue_until
from support.scripted_model import Script
from support.translating_works import BESCHRIJVING, DESCRIPTION
from support.translating_works import saving as translating
from support.work_texts import described


def breaking(error: Exception) -> Model:
    async def answer(_: list[ModelMessage], __: AgentInfo) -> ModelResponse:
        raise error

    return FunctionModel(answer)


@pytest.mark.parametrize(
    "rest",
    [
        breaking(ModelHTTPError(500, "fake", "Broke")),
        breaking(ValueError("Nobody thought of this")),
        breaking(TimeoutError()),
        Script([translating(description="null")] * 9),
        Script([]),
    ],
    ids=["500", "error", "timeout", "refused", "says nothing"],
)
def test_when_that_fails_the_work_is_curated_all_the_same(
    client: TestClient, scripts: list[Script | Model], signac: str, rest: Any
) -> None:
    """Without a failed try, and the queue goes on with the next work."""
    speak(client, "nl")
    # The model answers the tiny question as long as a script waits.
    scripts += [curating(), rest, choosing_each(verdict="no clear match")]

    assert curate(client, signac)["result"] == "curated"

    assert is_curated(client, signac)
    assert described(client, SIGNAC) == {"und": DESCRIPTION}
    assert queue_status(client)["counts"]["waiting"] == 0
    wave = artwork_id(client, "Die Welle.jpg")
    assert curate(client, wave)["result"] == "unable-to-match"


def test_a_model_that_is_away_is_waited_for_before_the_next_work(
    client: TestClient, scripts: list[Script | Model], signac: str
) -> None:
    speak(client, "nl")
    scripts += [curating(), breaking(ModelHTTPError(503, "fake", "Unavailable"))]

    assert curate(client, signac)["result"] == "curated"

    assert is_curated(client, signac)
    queue_until(client, lambda now: now["state"] == "lost" and not now["busy"])


def test_a_busy_catalog_only_holds_it_up(
    client: TestClient,
    scripts: list[Script | Model],
    signac: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    speak(client, "nl")
    scripts += [curating(), Script([translating(description=BESCHRIJVING)])]
    left = busy_for(monkeypatch, CuratorsTranslations, "keep")
    busy_for(monkeypatch, CuratorsTranslations, "left_after_curating")

    curate(client, signac)

    assert left == []
    assert described(client, SIGNAC)["nl"] == BESCHRIJVING


def test_a_fault_in_the_catalog_costs_only_the_translation(
    client: TestClient,
    scripts: list[Script | Model],
    signac: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    speak(client, "nl")
    scripts += [curating(), Script([translating(description=BESCHRIJVING)])]
    busy_for(monkeypatch, CuratorsTranslations, "keep", code=sqlite3.SQLITE_ERROR)

    assert curate(client, signac)["result"] == "curated"

    assert is_curated(client, signac)
