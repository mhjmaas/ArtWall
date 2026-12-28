"""The line of the model's test about writing in the language of Artwall."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.client import ClientFactory
from support.fake_model import DUTCH_TRANSLATION, FakeModel, open_model
from support.language_requests import speak
from support.lookup_requests import NOWHERE

IN_ENGLISH = (
    "Four women repair their nets on the beach, and the boats wait for the tide. The"
    " painter worked on it from 1874 to 1879."
)


def connect(client: TestClient, address: str, name: str = "fake-vl-8b") -> None:
    settings = {"address": address, "model": name}
    assert client.put("/api/curator/model", json=settings).status_code == 200


def run_test(client: TestClient) -> dict[str, Any]:
    response = client.post("/api/curator/model/test")
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def stored(client: TestClient) -> dict[str, Any]:
    result: dict[str, Any] = client.get("/api/curator/model").json()["test"]
    return result


def stored_file(client: TestClient) -> dict[str, Any]:
    data_dir: Path = client.app.state.settings.data_dir  # type: ignore[attr-defined]
    content = json.loads((data_dir / "curator_model.json").read_text())
    holds: dict[str, Any] = content["holds"]
    return holds


def asked_to_translate(model: FakeModel) -> list[dict[str, Any]]:
    bodies = [one["body"] for one in model.requests if one["body"]]
    return [one for one in bodies if "save_translation" in json.dumps(one)]


def test_in_english_nothing_is_translated(client: TestClient) -> None:
    with open_model() as model:
        connect(client, model.address)
        result = run_test(client)
        assert asked_to_translate(model) == []
    assert result["writing"] is None
    assert result["ready"] is True
    assert stored_file(client)["test"].keys() == {"lines", "problem"}


def test_in_dutch_it_shows_both_texts_also_later(
    client_factory: ClientFactory,
) -> None:
    with open_model() as model, client_factory() as client:
        speak(client, "nl")
        connect(client, model.address)
        result = run_test(client)
        request = json.dumps(asked_to_translate(model)[0], ensure_ascii=False)
    writing = result["writing"]
    assert writing["language"] == "nl"
    assert writing["passed"] is True
    assert writing["note"] is None
    assert writing["original"].startswith("Four women mend their nets")
    assert writing["translation"] == DUTCH_TRANSLATION
    assert writing["translation_language"] == "nl"
    assert "from English into Dutch" in request
    assert writing["original"] in request
    assert [line["id"] for line in result["lines"]][-1] == "steps"
    with client_factory() as again:
        assert stored(again) == result


@pytest.mark.parametrize(
    ("translation", "note"),
    [
        (IN_ENGLISH, told("translation-in-another-language", language="en")),
        (
            f"{DUTCH_TRANSLATION} It was the pride of the school and of the village.",
            told("translation-in-another-language", language="en"),
        ),
        (
            DUTCH_TRANSLATION.replace("1879", "1897"),
            told("translation-without-years", years=[1879]),
        ),
        (
            "Vier vrouwen herstellen hun netten op het strand.",
            told("translation-without-years", years=[1874, 1879]),
        ),
        (None, told("translation-not-saved")),
        (" \n ", told("translation-not-saved")),
    ],
)
def test_a_model_that_misses_only_this_is_ready(
    client: TestClient, translation: str | None, note: dict[str, Any]
) -> None:
    """It advises, so there is nothing to use anyway either."""
    speak(client, "nl")
    with open_model(translation=translation) as model:
        connect(client, model.address)
        result = run_test(client)
        assert result["writing"]["passed"] is False
        assert result["writing"]["note"] == note
        assert result["ready"] is True
        assert result["problem"] is None
        assert all(line["passed"] for line in result["lines"])
        anyway = client.post("/api/curator/model/use-anyway")
        assert anyway.json()["detail"] == told("model-missed-nothing")
        started = client.post("/api/curator/queue/start")
        assert started.status_code < 300, started.text


@pytest.mark.parametrize(
    "decade", ["In de jaren 1880", "In de jaren ’80", "Tegen het einde van de 19e eeuw"]
)
def test_a_decade_can_be_written_in_any_way(client: TestClient, decade: str) -> None:
    speak(client, "nl")
    written = DUTCH_TRANSLATION.replace("In de jaren tachtig van die eeuw", decade)
    with open_model(translation=written) as model:
        connect(client, model.address)
        assert run_test(client)["writing"]["passed"] is True


def test_what_it_wrote_is_kept_as_short_plain_text(client: TestClient) -> None:
    speak(client, "nl")
    written = f"Vier\x00 vrouwen.\n<b>{DUTCH_TRANSLATION}</b> " + DUTCH_TRANSLATION * 50
    with open_model(translation=written) as model:
        connect(client, model.address)
        translation = run_test(client)["writing"]["translation"]
    assert translation.startswith("Vier vrouwen. <b>Vier vrouwen herstellen")
    assert len(translation) < 1_000


@pytest.mark.parametrize("word", ["van ", "Van der ", "“a” ‘b’ ", "’ "])
def test_a_model_that_repeats_itself_holds_nothing_up(
    client: TestClient, word: str
) -> None:
    speak(client, "nl")
    with open_model(translation=word * 40_000) as model:
        connect(client, model.address)
        started = time.monotonic()
        writing = run_test(client)["writing"]
        assert time.monotonic() - started < 5
    assert writing["passed"] is False
    assert len(writing["translation"]) < 1_000


def test_a_model_that_does_not_answer_is_not_tried(client: TestClient) -> None:
    speak(client, "nl")
    connect(client, f"{NOWHERE}/v1")
    writing = run_test(client)["writing"]
    assert (writing["passed"], writing["note"]) == (False, told("not-tried"))
    assert (writing["original"], writing["translation"]) == ("", "")


def test_the_result_stays_with_the_language_that_it_was_tried_in(
    client: TestClient,
) -> None:
    speak(client, "nl")
    with open_model() as model:
        connect(client, model.address)
        result = run_test(client)
    speak(client, "en")
    assert stored(client) == result
    assert result["writing"]["language"] == "nl"


def test_a_model_that_was_tested_in_english_stays_ready_after_a_switch(
    client: TestClient,
) -> None:
    with open_model() as model:
        connect(client, model.address)
        result = run_test(client)
    speak(client, "nl")
    assert stored(client) == result
    assert result["ready"] is True


def test_a_switch_during_the_test_does_not_change_whose_result_it_is(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    speak(client, "nl")
    with open_model() as model:
        connect(client, model.address)
        reply = model.reply

        def switch_first(request: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            if "run_code" in json.dumps(request.get("tools", [])):
                speak(client, "en")
            return reply(request)

        monkeypatch.setattr(model, "reply", switch_first)
        result = run_test(client)
    assert result["writing"]["language"] == "nl"
    assert result["writing"]["passed"] is True
    assert stored(client) == result
