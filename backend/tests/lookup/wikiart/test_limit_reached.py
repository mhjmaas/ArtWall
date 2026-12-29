"""WikiArt says itself that its limit is reached, also when Artwall counted fewer
requests, because it seems to count all those from one internet address."""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.fake_wikiart import SEARCH, WikiArt
from support.wikiart_requests import ask_wikiart, give_keys


def search(client: TestClient, words: str = "port") -> tuple[int, object]:
    """Search WikiArt as a user does, and return the status and what it tells."""
    answer = client.post("/api/sources/wikiart/search", json={"words": words})
    return answer.status_code, answer.json().get("detail")


def let_the_wait_pass(data_dir: Path) -> None:
    """Make the 15 minutes be over, for a new Artwall that reads the count."""
    path = data_dir / "wikiart_hour.json"
    stored = json.loads(path.read_bytes())
    path.write_text(json.dumps({**stored, "limit_reached": time.time() - 901}))


def test_a_search_tells_when_artwall_tries_again(
    client: TestClient, wikiart: WikiArt
) -> None:
    give_keys(client)
    wikiart.limit_reached = True

    status, detail = search(client)

    assert status == 503
    assert isinstance(detail, dict)
    assert detail["code"] == "source-spent"
    assert detail["values"]["source"] == "WikiArt"
    assert 850 < detail["values"]["again_at"] - time.time() <= 900
    # It is not asked meanwhile, whatever a user looks for.
    asked = len(wikiart.requests)
    wikiart.limit_reached = False
    assert search(client, "cow")[0] == 503
    assert len(wikiart.requests) == asked


def test_signing_in_tells_it_too_and_does_not_count(
    client: TestClient, wikiart: WikiArt, settings: Settings
) -> None:
    wikiart.limit_reached = True
    answer = give_keys(client)
    assert answer["result"] == "unknown"
    assert answer["message"]["code"] == "source-spent"
    stored = json.loads((settings.data_dir / "wikiart_hour.json").read_bytes())
    assert (len(stored["requests"]), stored["sign_ins"]) == (1, [])


def test_after_a_restart_it_waits_as_long_and_then_asks(
    client: TestClient, wikiart: WikiArt, settings: Settings
) -> None:
    give_keys(client)
    wikiart.limit_reached = True
    search(client)
    asked = len(wikiart.requests)
    with TestClient(create_app(settings)) as restarted:
        assert search(restarted)[0] == 503
        assert len(wikiart.requests) == asked

    wikiart.limit_reached = False
    let_the_wait_pass(settings.data_dir)
    with TestClient(create_app(settings)) as later:
        assert [one["title"] for one in ask_wikiart(later, "port")]


def test_other_errors_are_no_spent_hour(client: TestClient, wikiart: WikiArt) -> None:
    give_keys(client)
    wikiart.broken = {SEARCH}
    status, detail = search(client)
    assert status == 502
    assert isinstance(detail, dict)
    assert (detail["code"], detail["values"]["status"]) == ("address-error", 500)
    wikiart.broken = set()
    assert ask_wikiart(client, "port")


def test_wrong_keys_stay_wrong_keys(client: TestClient, wikiart: WikiArt) -> None:
    assert give_keys(client, "wrong")["result"] == "refused"
    assert give_keys(client)["result"] == "accepted"
