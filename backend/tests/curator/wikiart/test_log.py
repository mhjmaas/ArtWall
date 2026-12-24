"""The Curator's log keeps what WikiArt answered, and never the user's keys."""

from __future__ import annotations

from fastapi.testclient import TestClient

from support.curating import curated, saving, searching
from support.fake_wikiart import ACCESS, SECRET, WikiArt
from support.scripted_model import Script


def test_the_log_has_no_key_and_no_session(
    client: TestClient, scripts: list[Script], signac: str, wikiart: WikiArt
) -> None:
    assert client.put("/api/curator/log", json={"on": True}).status_code == 200
    wikiart.repeats_keys = True
    scripts.append(
        Script(
            [
                searching("Signac La Rochelle"),
                [
                    (
                        "search_sources",
                        {"where": "wikiart", "words": "Signac La Rochelle"},
                    )
                ],
                saving(),
            ]
        )
    )

    curated(client, signac)

    [task] = client.get("/api/curator/log").json()["tasks"]
    log = client.get(f"/api/curator/log/{task['id']}").text
    assert "Port of La Rochelle" in log
    for secret in (ACCESS, SECRET, "session-key-"):
        assert secret not in log
