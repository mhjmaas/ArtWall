"""The first-time setup of an Artwall without any art: finishing it, what the Curator
does with the first work, and telling that the only picture was added in Artwall."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.first_setup.store import SetupStore
from support.client import rescan
from support.curating import choosing_each
from support.curator_runs import only_sources
from support.files import make_image
from support.pictures_to_add import lose, picture, put_in_new, saved, sent
from support.queue_requests import queue_status, queue_until
from support.scripted_model import Script


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    root.mkdir()
    return root


@pytest.fixture
def marks() -> dict[str, str]:
    return {}


def finish(client: TestClient) -> None:
    finished = client.post("/api/first-setup/finish")
    assert finished.status_code == 200, finished.text
    assert finished.json()["finished"] is True


def add_first(client: TestClient, holds: str, name: str = "First") -> dict[str, Any]:
    """Add a picture to a new folder, and say what that holds."""
    id = sent(client, picture(), f"{name}.jpg")["id"]
    work: dict[str, Any] = put_in_new(client, id, "", f"{name} folder", holds=holds)
    return work


def added_to(client: TestClient) -> str | None:
    """Return the folder that the only picture was added to, if it was."""
    answer = client.get("/api/first-setup/art")
    assert answer.status_code == 200, answer.text
    told: str | None = answer.json()["added_to"]
    return told


def test_the_curator_starts_with_the_first_work_of_art_that_is_added(
    client: TestClient, scripts: list[Script]
) -> None:
    only_sources(client)
    finish(client)
    status = queue_status(client)
    assert (status["started"], status["of"], status["state"]) == (True, 0, "done")

    add_first(client, "other", "Holiday")
    assert queue_status(client)["of"] == 0

    scripts.append(choosing_each())
    add_first(client, "art")

    queue_until(client, lambda now: now["counts"]["unable-to-match"] == 1)
    assert queue_status(client)["of"] == 1


def test_leaving_the_setup_halfway_starts_nothing(client: TestClient) -> None:
    client.put("/api/first-setup/step", json={"step": "ready"})

    add_first(client, "art")

    status = queue_status(client)
    assert (status["started"], status["of"], status["more"]) == (False, 0, 1)


def test_finishing_without_a_model_starts_nothing_later_either(
    client: TestClient,
) -> None:
    model = {"address": "http://model.example/v1", "model": "fake"}
    client.delete("/api/curator/model")
    finish(client)

    connected = client.put("/api/curator/model", json=model)
    assert connected.status_code == 200, connected.text
    add_first(client, "art")

    status = queue_status(client)
    assert (status["started"], status["of"], status["more"]) == (False, 0, 1)


def test_finishing_with_art_leaves_starting_to_the_user(client: TestClient) -> None:
    add_first(client, "art")

    finish(client)

    status = queue_status(client)
    assert (status["started"], status["of"], status["more"]) == (False, 0, 1)


def test_it_tells_whether_the_only_picture_was_added_in_artwall(
    client: TestClient, art_root: Path
) -> None:
    assert added_to(client) is None
    work = add_first(client, "art")
    assert added_to(client) == "First folder"
    rescan(client)
    assert added_to(client) == "First folder"

    make_image(art_root / "Copied" / "Boats.jpg", (10, 60, 120))
    rescan(client)
    assert added_to(client) is None

    lose(client, art_root, work["relative_path"])
    assert added_to(client) is None


def test_a_copied_picture_was_not_added(client: TestClient, art_root: Path) -> None:
    make_image(art_root / "Copied" / "Boats.jpg", (10, 60, 120))
    rescan(client)

    assert added_to(client) is None


def test_a_picture_in_the_art_root_itself_was_added_too(client: TestClient) -> None:
    saved(client, sent(client, picture())["id"], "")

    assert added_to(client) == ""


def test_starting_over_forgets_what_was_added(client: TestClient) -> None:
    add_first(client, "art")

    over = client.post("/api/start-over", json={"settings_too": False})
    assert over.status_code < 300, over.text
    rescan(client)

    # It is in the art root, as if it had been copied there.
    assert added_to(client) is None


def test_a_picture_hangs_also_when_the_setup_cannot_note_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(store: SetupStore, work: str) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(SetupStore, "note_added", full)

    add_first(client, "art")

    assert client.get("/api/scan/status").json()["count"] == 1
    assert added_to(client) is None
