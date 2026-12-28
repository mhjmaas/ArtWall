"""The Curator's queue over HTTP, with scripted models in place of a real one."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models.function import AgentInfo, FunctionModel

from artwall.app import create_app
from artwall.core.codes import told
from artwall.core.config import Settings
from support.client import rescan
from support.curating import (
    details,
    ended,
    matching_each,
    running,
    searching,
    start,
)
from support.curator_runs import artwork_id, mark_folders
from support.files import make_image
from support.language_requests import speak
from support.queue_requests import ask, queue_status, queue_until
from support.scripted_model import Script


def test_the_first_run_starts_only_when_the_user_starts_it(
    client: TestClient, scripts: list[Script]
) -> None:
    before = queue_status(client)
    assert before["state"] == "not-started"
    assert before["counts"]["waiting"] == 0
    scripts.extend(matching_each("La Rochelle") for _ in range(3))

    started = ask(client, "start")

    assert started["of"] == 3
    done = queue_until(client, lambda status: status["state"] == "done")
    assert done["counts"]["curated"] == 3
    assert (done["done"], done["of"]) == (3, 3)
    assert [work["title"] for work in done["finished"]] == [
        "La Rochelle",
        "La Rochelle",
        "La Rochelle",
    ]
    ai_image = details(client, artwork_id(client, "Prompt - neon cat.png"))
    assert ai_image["curation_status"] == "not-curated"


def test_the_works_that_it_did_last_follow_a_switch(
    client: TestClient, scripts: list[Script]
) -> None:
    """With the language of each title and of the notes, for a screen reader."""
    scripts.extend(matching_each("La Rochelle") for _ in range(3))
    ask(client, "start")
    done = queue_until(client, lambda status: status["state"] == "done")
    last = done["finished"][0]
    # Nobody told the language of what this source says.
    assert last["title_language"] == "und"
    save_title = {"title": "De haven", "language": "nl"}
    client.patch(f"/api/art/{last['id']}", json=save_title).raise_for_status()

    speak(client, "nl")

    told_now = queue_until(
        client, lambda status: status["finished"][0]["title"] == "De haven"
    )
    first, second, _ = told_now["finished"]
    assert (first["title_language"], first["status"]) == ("nl", "curated")
    assert (second["title"], second["title_language"]) == ("La Rochelle", "und")


def test_without_a_model_the_run_does_not_start(client: TestClient) -> None:
    client.delete("/api/curator/model")

    refused = client.post("/api/curator/queue/start")

    assert refused.status_code == 409
    assert refused.json()["detail"] == told("no-model")
    assert queue_status(client)["state"] == "no-model"


def test_curate_again_goes_first_and_waits_in_the_queue_while_it_is_paused(
    client: TestClient, scripts: list[Script]
) -> None:
    welle = artwork_id(client, "Die Welle.jpg")
    ask(client, "pause")
    ask(client, "start")

    waiting = start(client, welle)

    assert waiting == {"running": False, "waiting": True, "steps": [], "ended": None}
    assert details(client, welle)["curation_status"] == "waiting"
    scripts.extend(matching_each("La Rochelle") for _ in range(3))
    ask(client, "continue")
    assert ended(client, welle) == {"result": "curated", "message": told("curated")}
    done = queue_until(client, lambda status: status["state"] == "done")
    assert done["finished"][-1]["id"] == welle


def test_a_work_that_reaches_a_limit_three_times_is_unable_to_match(
    client: TestClient, scripts: list[Script]
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    endless = [searching("Signac")] * 40
    scripts.extend(Script(endless) for _ in range(3))

    start(client, signac)

    assert ended(client, signac) == {
        "result": "unable-to-match",
        "message": told("no-match-found"),
    }
    work = details(client, signac)
    assert work["curation_status"] == "unable-to-match"
    assert work["curators_notes"] is None
    assert work["artwalls_notes"] == [told("gave-up-after-requests")]
    assert scripts == []


def test_when_the_model_does_not_answer_the_queue_waits_and_tries_again_now(
    client: TestClient, scripts: list[Script | FunctionModel]
) -> None:
    def refuse(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ModelHTTPError(503, "fake", "Unavailable")

    scripts.append(FunctionModel(refuse))
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    start(client, signac)

    lost = queue_until(client, lambda status: status["state"] == "lost")
    assert lost["counts"]["waiting"] == 1
    assert 55 <= lost["retry_in"] <= 60
    assert details(client, signac)["curation_status"] == "waiting"

    scripts.append(matching_each("La Rochelle"))
    ask(client, "try-again")
    done = queue_until(client, lambda status: status["state"] == "not-started")
    assert done["counts"]["curated"] == 1


def test_new_art_that_a_scan_finds_joins_the_queue_once_the_run_started(
    client: TestClient, scripts: list[Script], art_root: Path
) -> None:
    ask(client, "pause")
    ask(client, "start")
    make_image(art_root / "Seascapes" / "Die Welle 2.jpg", (10, 40, 140))
    make_image(art_root / "AI images" / "Prompt - neon dog.png", (240, 0, 240))

    rescan(client)

    status = queue_status(client)
    assert status["counts"]["waiting"] == 4
    new = details(client, artwork_id(client, "Die Welle 2.jpg"))
    assert new["curation_status"] == "waiting"


def test_works_marked_as_art_later_are_curated_only_when_the_user_says_so(
    client: TestClient,
) -> None:
    ask(client, "pause")
    ask(client, "start")

    mark_folders(client, {"Family photos": "art"})

    assert queue_status(client)["more"] == 1
    assert queue_status(client)["counts"]["waiting"] == 3
    added = ask(client, "more")
    assert (added["more"], added["counts"]["waiting"]) == (0, 4)


def test_a_scan_that_moves_a_busy_work_loses_nothing_of_what_the_curator_found(
    client: TestClient, scripts: list[Script], art_root: Path
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    script = matching_each("La Rochelle")
    script.hold_before = 1
    scripts.append(script)
    start(client, signac)
    running(client, signac)
    folder = art_root / "By Artist" / "Signac"
    (folder / "Paul Signac - La Rochelle.jpg").rename(folder / "Moved.jpg")
    rescan(client)

    script.gate.set()

    assert ended(client, signac) == {"result": "curated", "message": told("curated")}
    moved = details(client, artwork_id(client, "Moved.jpg"))
    assert (moved["title"], moved["curation_status"]) == ("La Rochelle", "curated")
    assert queue_status(client)["counts"]["waiting"] == 0


def test_the_queue_and_its_pause_survive_a_restart(
    client: TestClient, settings: Settings
) -> None:
    ask(client, "pause")
    ask(client, "start")

    with TestClient(create_app(settings)) as restarted:
        status = queue_status(restarted)

    assert status["state"] == "paused"
    assert status["counts"]["waiting"] == 3


def test_a_work_deleted_while_it_is_curated_leaves_the_queue(
    client: TestClient, scripts: list[Script], art_root: Path
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")
    script = matching_each("La Rochelle")
    script.hold_before = 1
    scripts.append(script)
    start(client, signac)
    running(client, signac)
    (art_root / "By Artist" / "Signac" / "Paul Signac - La Rochelle.jpg").unlink()
    rescan(client)

    script.gate.set()

    assert ended(client, signac)["result"] == "failed"
    status = queue_until(client, lambda status: not status["busy"])
    assert status["counts"]["waiting"] == 0
