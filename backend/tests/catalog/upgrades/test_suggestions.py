"""What an update does with what the Curator suggested for the lists."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.list_requests import suggested_tags
from support.recorded_catalog import put_back, recorded


@pytest.mark.parametrize("structure", [one for one in recorded() if one < 24])
def test_what_the_curator_suggested_before_is_in_english(
    recorded_settings: Settings, structure: int
) -> None:
    """Also what was dismissed, which stays so."""
    data_dir = recorded_settings.data_dir
    put_back(structure, data_dir)
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.executemany(
            "INSERT INTO list_suggestions (list_name, name_key, name, description,"
            " reason, starter, dismissed) VALUES ('tag', ?, ?, 'The sea.', '', 0, ?)",
            [("waves", "Waves", 0), ("clouds", "Clouds", 1)],
        )
        connection.commit()

    with TestClient(create_app(recorded_settings)) as client:
        assert suggested_tags(client) == {"Waves": "en"}
        catalog = client.app.state.catalog  # type: ignore[attr-defined]
        before = catalog.lists.suggested_elsewhere("nl")
        assert (before.waiting, before.dismissed) == (
            {"tag": ["Waves"]},
            {"tag": ["Clouds"]},
        )
