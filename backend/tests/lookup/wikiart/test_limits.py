"""Asking WikiArt no more than it allows in an hour, and telling when it can be asked
again."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from support.fake_wikiart import WikiArt
from support.lookup_requests import listed
from support.wikiart_requests import ask_wikiart, give_keys


def allow(client: TestClient, per_hour: object) -> None:
    """Set how often WikiArt can be asked in an hour."""
    limits = {"per_minute": 6_000, "at_once": 1, "per_hour": per_hour}
    response = client.put("/api/sources/wikiart", json=limits)
    assert response.status_code == 200, response.text


def test_only_wikiart_has_a_limit_for_the_hour(client: TestClient) -> None:
    sources = listed(client)
    wikiart = sources["wikiart"]
    assert (wikiart["per_minute"], wikiart["at_once"], wikiart["per_hour"]) == (
        240,
        1,
        400,
    )
    assert wikiart["default_per_hour"] == 400
    assert wikiart["known"] is True
    assert sources["the-met"]["per_hour"] is None

    allow(client, "1,000")
    assert listed(client)["wikiart"]["per_hour"] == 1_000
    refused = client.put("/api/sources/wikiart", json={"per_hour": 0})
    assert [one["loc"][-1] for one in refused.json()["detail"]] == ["per_hour"]


def test_a_spent_hour_tells_when_wikiart_can_be_asked_again(
    client: TestClient, wikiart: WikiArt
) -> None:
    """Signing in, the search, and the details count. Pictures do not, and neither
    does what was kept."""
    give_keys(client)
    allow(client, 4)
    cow = ask_wikiart(client, "yellow cow")[0]

    spent = client.post("/api/sources/wikiart/search", json={"words": "port"})

    assert spent.status_code == 503
    detail = spent.json()["detail"]
    assert detail["text"] == "WikiArt can be asked again at {time}."
    assert 3_500 < detail["time"] - time.time() <= 3_600
    assert 3_500 < int(spent.headers["Retry-After"]) <= 3_601
    assert client.get(cow["picture_url"]).status_code == 200
    assert ask_wikiart(client, "yellow cow")[0]["title"] == cow["title"]
    assert len([one for one in wikiart.asked if "." not in one]) == 4


def test_results_stay_when_the_hour_ends_before_their_details(
    client: TestClient,
) -> None:
    give_keys(client)
    allow(client, 2)
    [port] = ask_wikiart(client, "port la rochelle")
    assert (port["title"], port["has_more"]) == ("Port of La Rochelle", True)

    details = client.post(f"/api/lookup/results/{port['reference']}/details")
    assert details.status_code == 503
    assert details.json()["detail"]["text"] == "WikiArt can be asked again at {time}."


def test_after_ten_checks_the_keys_wait(client: TestClient, wikiart: WikiArt) -> None:
    for _ in range(10):
        assert give_keys(client, "wrong")["result"] == "refused"
    answer = give_keys(client)
    assert answer["result"] == "unknown"
    assert answer["message"]["text"] == "WikiArt can check keys again at {time}."
    assert answer["message"]["time"] > time.time()
    assert len(wikiart.requests) == 10


def test_a_test_of_the_source_tells_the_time_too(client: TestClient) -> None:
    give_keys(client)
    allow(client, 1)
    given = {"id": "wikiart", "words": "port", "per_hour": 1}
    answer = client.post("/api/sources/test", json=given).json()
    assert answer["problem"] == "busy"
    assert answer["message"]["text"] == "WikiArt can be asked again at {time}."
