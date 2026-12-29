"""An order goes on when the catalog is busy, when something unexpected goes wrong with
one work, and while the settings of the sources cannot be read."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.catalog.store import Catalog
from artwall.catalog.translating import saving
from artwall.catalog.translating.store import TranslationStore
from artwall.core.config import Settings
from artwall.curator.queue.runner import CuratorQueue
from artwall.curator.translating.runner import TranslationOrders
from support.busy_catalog import busy_for, failing_with
from support.fake_wikidata import Wikidata
from support.language_requests import speak
from support.naming import switch_source
from support.translating import (
    BRIDGE,
    HARVEST,
    MILL,
    at_wikidata,
    fetched,
    finished,
    held,
    know,
    match,
    order,
    shown,
    stop,
    translations,
    until,
)


@pytest.fixture
def three(client: TestClient, wikidata: Wikidata) -> None:
    for item, path, english, dutch in (
        ("Q10", HARVEST, "The Harvest", "De oogst"),
        ("Q11", MILL, "The Mill", "De molen"),
        ("Q12", BRIDGE, "The Bridge", "De brug"),
    ):
        know(wikidata, item, english, dutch)
        match(client, path, english, at_wikidata(wikidata, item))
    speak(client, "nl")


def busy(
    monkeypatch: pytest.MonkeyPatch, owner: type, name: str, times: int
) -> list[int]:
    """Have a method of the catalog fail so many times, as while another program has the
    file. The list gets a number for each time."""
    works = getattr(owner, name)
    failed: list[int] = []

    def method(self: object, *given: Any, **named: Any) -> Any:
        if len(failed) < times:
            failed.append(1)
            raise failing_with(sqlite3.SQLITE_BUSY)
        return works(self, *given, **named)

    monkeypatch.setattr(owner, name, method)
    return failed


def snapshot(client: TestClient) -> int:
    number: int = client.get("/api/scan/status").json()["snapshot"]
    return number


@pytest.mark.usefixtures("three")
def test_a_publish_that_failed_is_done_later(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Or open walls would not hear of what was found. The next order runs too."""
    before = snapshot(client)
    failed = busy(monkeypatch, Catalog, "publish", times=2)

    fetched(client)

    until(lambda: snapshot(client) > before)
    assert len(failed) == 2
    assert "An order for translations could not go on" in caplog.text
    know_more = translations(client)
    assert know_more["can_fetch"] is False


@pytest.mark.usefixtures("three")
def test_an_order_runs_after_a_failure_at_the_end_of_the_one_before(
    client: TestClient, wikidata: Wikidata, monkeypatch: pytest.MonkeyPatch
) -> None:
    fetched(client)
    know(wikidata, "Q13", "The Ferry", "Het veer")
    match(client, MILL, "The Ferry", at_wikidata(wikidata, "Q13"))
    busy(monkeypatch, Catalog, "publish", times=1)
    fetched(client)
    know(wikidata, "Q14", "The Dike", "De dijk")
    match(client, MILL, "The Dike", at_wikidata(wikidata, "Q14"))

    fetched(client)

    assert shown(client, MILL)[0] == "De dijk"


@pytest.mark.usefixtures("three")
def test_an_order_that_could_not_be_stopped_goes_on(
    settings: Settings,
    client: TestClient,
    wikidata: Wikidata,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    busy(monkeypatch, TranslationStore, "stop", times=1)

    def try_to_stop() -> None:
        with pytest.raises(sqlite3.OperationalError):
            stop(client)

    with held(wikidata, lambda: None):
        order(client)
        try_to_stop()

    finished(client)
    assert shown(client, HARVEST)[0] == "De oogst"


def test_closing_goes_on_whatever_part_fails(
    here: Settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    closed: list[str] = []
    for owner, name in ((TranslationOrders, "orders"), (CuratorQueue, "queue")):

        async def fail(self: object, name: str = name) -> None:
            closed.append(name)
            raise sqlite3.OperationalError("database is locked")

        monkeypatch.setattr(owner, "close", fail)

    app = create_app(here)
    with TestClient(app):
        pass

    assert closed == ["orders", "queue"]
    assert caplog.text.count("could not be closed") == 2
    # The last ones are closed as well.
    with pytest.raises(RuntimeError, match="closed"):
        app.state.scan_manager.request_execution("manual")


@pytest.mark.usefixtures("three")
def test_a_busy_catalog_does_not_keep_the_orders_from_closing(
    here: Settings, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    app = create_app(here)
    with TestClient(app) as client:
        busy(monkeypatch, Catalog, "publish", times=1_000)
        order(client)
        until(lambda: "could not go on" in caplog.text)

    assert "What was fetched could not be published" in caplog.text


@pytest.mark.parametrize("where", ["reading", "saving"])
@pytest.mark.usefixtures("three")
def test_something_unexpected_with_one_work_costs_no_other(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    where: str,
) -> None:
    """The work is tried once more, and then counts as one that lacks something."""
    tries: list[int] = []

    def breaking(works: Callable[..., Any]) -> Callable[..., Any]:
        def method(*given: Any, **named: Any) -> Any:
            if "Q11" in str(given):
                tries.append(1)
                raise ValueError("Nobody expected this")
            return works(*given, **named)

        return method

    if where == "reading":
        path = "artwall.lookup.linked.items.own_details"
        from artwall.lookup.linked import items

        monkeypatch.setattr(path, breaking(items.own_details))
    else:
        monkeypatch.setattr(
            saving, "with_settled_titles", breaking(saving.with_settled_titles)
        )

    told = fetched(client)

    assert shown(client, HARVEST)[0] == "De oogst"
    assert shown(client, BRIDGE)[0] == "De brug"
    assert shown(client, MILL)[0] == "The Mill"
    assert (told["works_lacking"], told["unanswered"]) == (3, [])
    assert 2 <= len(tries) <= 6
    assert "Nobody expected this" in caplog.text


@pytest.mark.usefixtures("three")
def test_an_order_waits_while_the_sources_cannot_be_read(
    client: TestClient, settings: Settings, wikidata: Wikidata
) -> None:
    file = settings.data_dir / "sources.json"
    readable = file.read_bytes()

    with held(wikidata, lambda: _damage(file)):
        order(client)
        until(lambda: file.read_bytes() != readable)
        know_during = translations(client)

    assert know_during["orders"][0]["waits_for"] == []
    file.write_bytes(readable)
    finished(client)
    assert shown(client, BRIDGE)[0] == "De brug"


def _damage(file: Path) -> None:
    file.write_text("{", encoding="utf-8")


@pytest.mark.usefixtures("three")
def test_an_order_waits_for_a_source_that_is_switched_off(
    client: TestClient, wikidata: Wikidata, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("artwall.curator.translating.fetching.AT_ONCE", 1)
    off: list[int] = []

    def switch_off(_: object) -> None:
        if not off:
            off.append(1)
            switch_source(client, "Wikidata", on=False)

    wikidata.before_answering = switch_off
    order(client)

    def waits() -> bool:
        orders = translations(client)["orders"]
        return bool(orders) and orders[0]["waits_for"] == ["Wikidata"]

    until(waits)
    assert translations(client)["orders"][0]["done"] < 3
    asked = len(wikidata.requests)
    switch_source(client, "Wikidata", on=True)

    finished(client)
    assert len(wikidata.requests) > asked
    assert shown(client, BRIDGE)[0] == "De brug"


@pytest.mark.usefixtures("three")
def test_a_fault_in_saving_a_turn_does_not_keep_the_order_for_ever(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Such as a wrong statement, which fails for every work each time."""
    left = busy_for(
        monkeypatch, TranslationStore, "keep_names", 1_000, sqlite3.SQLITE_ERROR
    )

    told = fetched(client)

    assert told["orders"] == []
    assert len(left) > 990
    assert shown(client, HARVEST)[0] == "The Harvest"
