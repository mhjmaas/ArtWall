"""Who is offered translations after an update."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog.store import Catalog
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.orders import is_only_fetched
from artwall.core.config import Settings
from support.language_requests import speak
from support.recorded_catalog import put_back, recorded


@pytest.mark.parametrize("structure", [one for one in recorded() if one < 25])
def test_an_older_artwall_offers_nothing_until_somebody_switches(
    recorded_settings: Settings, structure: int
) -> None:
    """Its texts are in English, or in a language that nobody kept."""
    put_back(structure, recorded_settings.data_dir)

    with TestClient(create_app(recorded_settings)) as client:
        assert not client.get("/api/translations").json()["is_offered"]
        speak(client, "nl")
        assert client.get("/api/translations").json()["is_offered"]


def test_one_that_was_in_another_language_was_switched_to_it(
    recorded_settings: Settings,
) -> None:
    """No release spoke another language yet, but a version in between did."""
    data_dir = recorded_settings.data_dir
    put_back(24, data_dir)
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.execute("UPDATE shown_language SET language = 'nl'")
        connection.commit()
    (data_dir / "language.json").write_text('{"language": "nl"}', encoding="utf-8")

    with TestClient(create_app(recorded_settings)) as client:
        told = client.get("/api/translations").json()
        assert (told["language"], told["is_offered"]) == ("nl", True)


@pytest.mark.parametrize("structure", [25, 26])
def test_an_order_that_waited_goes_on_for_the_sources_alone(
    recorded_settings: Settings, structure: int
) -> None:
    """Since structure 27, the Curator carries out orders too. Once it has a model, it is
    offered to do the rest of this one."""
    data_dir = recorded_settings.data_dir
    put_back(structure, data_dir)
    catalog = Catalog(data_dir)

    now = catalog.translations.read(CanAsk())
    [waiting] = now.orders

    assert (waiting.by_curator, waiting.step, waiting.names) == (False, "sources", 0)
    with catalog.connect() as connection:
        assert is_only_fetched(connection, "nl")
    assert (waiting.language, waiting.works, waiting.done) == ("nl", 2, 1)
    assert catalog.queue.progress().to_translate == 0


@pytest.mark.parametrize("tries", [0, 3])
def test_an_order_that_ran_before_structure_28_tells_what_failed_in_it(
    recorded_settings: Settings, tries: int
) -> None:
    """A work that is done after three tries failed, and the others count as
    translated. Nobody kept when it was asked for."""
    data_dir = recorded_settings.data_dir
    put_back(27, data_dir)
    with closing(sqlite3.connect(data_dir / "catalog.sqlite3")) as connection:
        connection.execute("UPDATE names_to_translate SET tries = 3")
        connection.execute(
            "UPDATE translation_queue SET step = 20, by_curator = 1, tries = ?",
            (tries,),
        )
        # It lacks a text in Dutch, whatever its title is by now.
        connection.execute(
            "UPDATE artworks SET kind = 'art', curation_status = 'curated'"
            " WHERE number IN (SELECT work FROM translation_queue)"
        )
        connection.execute("DELETE FROM artwork_texts WHERE language = 'nl'")
        connection.commit()
    catalog = Catalog(data_dir)

    [told] = catalog.queue.progress().following.untranslated
    catalog.translations.next_turn(CanAsk(), CanAsk(), 1)
    after = catalog.queue.progress().following

    assert (told.language, len(told.works), told.names) == ("nl", int(tries == 3), 1)
    assert after.untranslated == (told,)
    with catalog.connect() as connection:
        [ended] = connection.execute("SELECT * FROM ended_orders").fetchall()
    assert (ended["works"], ended["names"]) == (int(tries == 0), 0)
    assert ended["seconds"] is None


def test_an_order_from_before_structure_29_only_adds_what_is_missing(
    recorded_settings: Settings,
) -> None:
    put_back(28, recorded_settings.data_dir)
    catalog = Catalog(recorded_settings.data_dir)
    [waiting] = catalog.translations.read(CanAsk()).orders
    assert (waiting.language, waiting.works) == ("nl", 2)

    with catalog.connect() as connection:
        for table in ("translation_queue", "names_to_translate"):
            marks = connection.execute(f"SELECT again FROM {table}").fetchall()
            assert [tuple(one) for one in marks] == [(None,)]
