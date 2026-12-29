"""Names and titles that are hidden while the model translates them, or before."""

from __future__ import annotations

from functools import partial
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.artworks.origins import CURATOR
from artwall.artworks.texts import Text
from artwall.catalog.translating.names.named import ListedKey
from artwall.curator.translating.names import Names, names_task
from support.artist_names import catalog_of
from support.client import rescan
from support.copies import copy_to
from support.edit_requests import detail, save
from support.file_name_requests import switch
from support.files import make_image
from support.language_requests import speak
from support.list_requests import add, change
from support.pictures_to_add import mark
from support.scripted_model import Script
from support.translating import until
from support.translating_works import (
    BESCHRIJVING,
    DESCRIPTION,
    ask,
    naming,
    saving,
    state,
    translated,
)
from support.work_texts import give_texts, stored_texts

BRIDGE = "Art/Zebra.png"
COPY = "Private/Zoé Vector - Secret bridge (1950).png"
SECRETS = "Secrets/Night.png"


@pytest.fixture
def bridge(harvest: TestClient, art_root: Path) -> TestClient:
    """A work whose title and artist only the name of a copy tells, in a folder that is
    art until a test hides it."""
    make_image(art_root / BRIDGE, (200, 10, 33))
    copy_to(art_root, BRIDGE, COPY)
    rescan(harvest)
    switch(harvest, True)
    mark(harvest, "Private", "art")
    speak(harvest, "en")
    save(harvest, {"tags": ["corn cart"]}, BRIDGE)
    speak(harvest, "nl")
    give_texts(harvest, "description", BRIDGE, en=Text(DESCRIPTION, CURATOR))
    assert detail(harvest, BRIDGE)["artist"] == "Zoé Vector"
    return harvest


def test_an_artist_whom_only_a_folder_told_that_is_hidden_meanwhile(
    bridge: TestClient, scripts: list[Script | Model]
) -> None:
    script = Script([[("save_names", {"names_given": []})], naming("korenkar")])
    script.hold_before = 0
    texts = Script([saving(description=BESCHRIJVING)])
    scripts += [script, texts]
    ask(bridge, BRIDGE)
    assert script.held.wait(10)

    mark(bridge, "Private", None)
    script.gate.set()
    until(lambda: not state(bridge, BRIDGE)[1])

    assert "Vector" in str(script.requests[0])
    assert "Vector" not in str(script.requests[1:]) + str(texts.requests)
    assert detail(bridge, BRIDGE)["tags"] == ["korenkar"]
    assert state(bridge, BRIDGE) == (False, False)


@pytest.mark.parametrize("kind", ["artist", "style", "tags", "collections"])
def test_an_entry_that_only_hidden_works_have_meanwhile(
    harvest: TestClient, scripts: list[Script | Model], art_root: Path, kind: str
) -> None:
    """Also for names of no work in particular."""
    make_image(art_root / SECRETS, (3, 90, 9))
    rescan(harvest)
    mark(harvest, "Secrets", "art")
    speak(harvest, "en")
    save(harvest, {"tags": ["corn cart"]}, "Art/Mill.jpg")
    if kind == "style":
        add(harvest, "styles", "Our secret")
    value: object = "Our secret" if kind in ("artist", "style") else ["Our secret"]
    save(harvest, {kind: value}, SECRETS)
    if kind != "artist":
        # Otherwise it is one of those that the Curator chooses from for any work.
        lists = "styles" if kind == "style" else kind
        change(harvest, lists, "Our secret", curator_may_use=False)
    speak(harvest, "nl")
    with catalog_of(harvest) as connection:
        ids = [
            ListedKey(list_name, entry_id)
            for list_name, entry_id in connection.execute(
                "SELECT list_name, id FROM entry_texts JOIN list_entries"
                " ON id = entry_id WHERE text IN (?, ?)",
                ("Our secret", "corn cart"),
            )
        ]
    store = harvest.app.state.catalog.translations.names  # type: ignore[attr-defined]
    names = Names("nl")
    task = names_task(names, partial(store.lacking, "nl", ids))
    script = Script([[("save_names", {"names_given": []})], naming("korenkar")])
    script.hold_before = 0
    scripts.append(script)
    curator = harvest.app.state.curator  # type: ignore[attr-defined]
    running = harvest.portal.start_task_soon(curator.run, task)  # type: ignore[union-attr]
    assert script.held.wait(10)

    mark(harvest, "Secrets", "ai-image")
    script.gate.set()
    running.result(10)

    assert "Our secret" in str(script.requests[0])
    assert "Our secret" not in str(script.requests[1:])
    assert [one.name for one in names.accepted] == ["korenkar"]


@pytest.mark.parametrize("is_translated", [False, True])
def test_a_title_that_only_a_hidden_file_tells_is_not_asked_for_again(
    bridge: TestClient, scripts: list[Script | Model], is_translated: bool
) -> None:
    """Neither is what the Curator made of it while it knew that."""
    save(bridge, {"artist": None}, BRIDGE)
    if is_translated:
        title = stored_texts(bridge, "title", BRIDGE)["und"]
        made = Text("The hidden viaduct", CURATOR, made_from="und")
        give_texts(bridge, "title", BRIDGE, und=title, en=made)
    mark(bridge, "Private", None)
    names = Script([naming("korenkar")])
    texts = Script([saving(description=BESCHRIJVING, title="De brug")])
    scripts += [names, texts]

    translated(bridge, BRIDGE)

    asked = str(names.requests) + str(texts.requests)
    assert "Secret" not in asked
    assert "viaduct" not in asked
    assert state(bridge, BRIDGE) == (False, False)
    assert not ask(bridge, BRIDGE)

    mark(bridge, "Private", "art")
    assert state(bridge, BRIDGE) == (True, False)
