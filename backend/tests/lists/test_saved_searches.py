"""The names of the lists that saved searches filter by, through the API."""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import closing

from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.edit_requests import save
from support.list_requests import entry, lists, names, saved_search, search, total

PICNICS = {"tags": ["picnics"]}


def test_a_saved_search_finds_a_name_that_comes_later(client: TestClient) -> None:
    """Also when no list has it yet, or no more."""
    search(client, "Later", tags=["Picnics"], collections=["sidecar:Hall"])
    assert saved_search(client, "Later")["tags"] == ["Picnics"]
    assert "Picnics" not in names(lists(client), "tags")
    assert total(client, collection="saved-search:Later") == 0

    save(client, {"tags": ["picnics"], "collections": ["Hall"]})

    assert total(client, collection="saved-search:Later") == 1
    assert entry(lists(client), "tags", "picnics")["searches"] == 1
    assert saved_search(client, "Later")["collections"] == ["sidecar:Hall"]


def test_a_saved_search_waits_for_a_change_of_the_lists(
    client: TestClient, settings: Settings
) -> None:
    """Its new names can be added by somebody else just then."""
    path = settings.data_dir / "catalog.sqlite3"
    saved = threading.Thread(target=search, args=(client, "Later"), kwargs=PICNICS)
    with closing(sqlite3.connect(path)) as other:
        other.execute("BEGIN IMMEDIATE")
        added = other.execute(
            "INSERT INTO list_entries (list_name, name_key, name, description,"
            " curator_may_use, from_files, by_user, listed)"
            " VALUES ('tag', 'picnics', 'Picnics', '', 1, 0, 1, 1)"
        ).lastrowid
        other.execute(
            "INSERT INTO entry_texts VALUES (?, 'name', 'en', 'Picnics', 'picnics',"
            """ 'picnics', '{"type": "user"}', NULL, 0)""",
            (added,),
        )
        saved.start()
        # It must not go on, which nothing tells.
        time.sleep(0.3)
        other.commit()
    saved.join(10)
    assert saved_search(client, "Later")["tags"] == ["Picnics"]


def test_a_collection_without_a_name_is_left_out_of_a_saved_search(
    client: TestClient,
) -> None:
    search(client, "Odd", collections=["sidecar: "])
    assert saved_search(client, "Odd")["collections"] == []
    assert client.get("/api/art/options").status_code == 200
