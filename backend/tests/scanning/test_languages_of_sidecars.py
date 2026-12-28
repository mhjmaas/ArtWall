"""What a scan does when a sidecar tells its language, or another one, only later."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, FILE, USER, Origin
from artwall.artworks.texts import Text
from support.client import ClientFactory, rescan, wait_for_art
from support.edit_requests import detail, save
from support.files import make_image
from support.language_requests import speak
from support.list_requests import rename
from support.sidecars import DUTCH, HARBOR, called, write_sidecar
from support.work_texts import described, give_texts, stored_texts, titled

NAMES = ("Jeroen van Aken", "schepen", "Zeegezichten")
WIKIDATA = Origin("source", "Wikidata", "https://www.wikidata.org/wiki/Q1")


def hang(client: TestClient, art_root: Path, **fields: object) -> None:
    """Add a picture with a sidecar, which tells no language unless that is given."""
    make_image(art_root / HARBOR, (10, 20, 30))
    write_sidecar(art_root, HARBOR, {**DUTCH, "language": None, **fields})
    rescan(client)


@pytest.mark.parametrize("before", [None, "de"])
def test_the_next_scan_follows_a_language_that_is_added_or_changed(
    client: TestClient, art_root: Path, before: str | None
) -> None:
    hang(client, art_root, language=before)
    assert set(titled(client, HARBOR)) == {before or "und"}

    write_sidecar(art_root, HARBOR, DUTCH)
    # Any scan does, also one that takes the pictures from the catalog.
    make_image(art_root / "Albums" / "Another.png", (90, 20, 30))
    wait_for_art(client, lambda page: page["total"] == 5, timeout=10)

    assert titled(client, HARBOR) == {"nl": "De haven"}
    assert described(client, HARBOR) == {"nl": "Schepen in de avond."}
    for name in NAMES:
        assert called(client, name) == {"nl": name}


@pytest.mark.parametrize(
    "now", [{**DUTCH, "language": None}, {"language": "x"}, [], None]
)
def test_a_language_that_a_sidecar_no_longer_tells_stays(
    client: TestClient, art_root: Path, now: object
) -> None:
    hang(client, art_root, language="nl")
    write_sidecar(art_root, HARBOR, now)
    if now is None:
        (art_root / HARBOR).with_suffix(".json").unlink()

    rescan(client)

    assert titled(client, HARBOR) == {"nl": "De haven"}
    assert called(client, "schepen") == {"nl": "schepen"}


def test_only_words_that_the_sidecar_still_has_get_its_language(
    client: TestClient, art_root: Path
) -> None:
    """A sidecar is imported once, so the catalog can have the words from before it was
    translated."""
    hang(client, art_root, title="The harbor")

    write_sidecar(art_root, HARBOR, DUTCH)
    rescan(client)

    assert titled(client, HARBOR) == {"und": "The harbor"}
    assert described(client, HARBOR) == {"nl": "Schepen in de avond."}


def test_what_a_user_a_source_or_the_curator_gave_stays_as_it_is(
    client: TestClient, art_root: Path
) -> None:
    hang(client, art_root)
    title = {"en": Text("The Harbor", WIKIDATA), "nl": Text("Aan de haven", USER)}
    give_texts(client, "title", HARBOR, **title, und=Text("De haven", FILE))
    text = {"en": Text("Schepen in de avond.", CURATOR)}
    give_texts(client, "description", HARBOR, **text)
    save(client, {"tags": ["schepen", "zeilen"]}, HARBOR)
    rename(client, "collections", "Zeegezichten", to="Seascapes")

    write_sidecar(art_root, HARBOR, {**DUTCH, "tags": ["schepen", "zeilen"]})
    rescan(client)

    assert stored_texts(client, "title", HARBOR) == {
        **title,
        "und": Text("De haven", FILE),
    }
    assert stored_texts(client, "description", HARBOR) == text
    assert called(client, "schepen") == {"nl": "schepen"}
    assert called(client, "zeilen") == {"en": "zeilen"}
    assert called(client, "Seascapes")["en"] == "Seascapes"


def test_a_description_that_a_user_emptied_stays_empty(
    client: TestClient, art_root: Path
) -> None:
    hang(client, art_root)
    cleared = {"nl": Text("", USER), "und": Text("Schepen in de avond.", FILE)}
    give_texts(client, "description", HARBOR, **cleared)

    write_sidecar(art_root, HARBOR, DUTCH)
    rescan(client)

    assert stored_texts(client, "description", HARBOR) == cleared


def test_a_translation_follows_the_text_that_it_was_made_from(
    client: TestClient, art_root: Path
) -> None:
    hang(client, art_root)
    english = Text("The harbor", CURATOR, made_from="und")
    give_texts(client, "title", HARBOR, und=Text("De haven", FILE), en=english)

    write_sidecar(art_root, HARBOR, DUTCH)
    rescan(client)

    assert stored_texts(client, "title", HARBOR) == {
        "nl": Text("De haven", FILE),
        "en": Text("The harbor", CURATOR, made_from="nl"),
    }
    for words in ("The harbor", "De haven"):
        found = client.get("/api/art", params={"q": words}).json()["items"]
        assert [one["relative_path"] for one in found] == [HARBOR]


def test_sidecars_that_disagree_about_a_name_do_not_change_it_with_every_scan(
    client: TestClient, art_root: Path
) -> None:
    hang(client, art_root, language="nl")
    other = "Albums/Port.png"
    make_image(art_root / other, (90, 20, 30))
    write_sidecar(art_root, "Albums/Port.png", {"language": "de", "tags": ["schepen"]})
    for _ in range(2):
        rescan(client)
        assert called(client, "schepen") == {"nl": "schepen"}

    # Now none of them says that it is Dutch.
    write_sidecar(art_root, HARBOR, {**DUTCH, "language": "de"})
    rescan(client)
    assert called(client, "schepen") == {"de": "schepen"}


def test_a_missing_work_that_returns_follows_its_sidecar(
    client: TestClient, art_root: Path
) -> None:
    hang(client, art_root)
    picture, away = art_root / HARBOR, art_root.parent / "Harbor.png"
    picture.rename(away)
    rescan(client)
    assert titled(client, HARBOR) == {"und": "De haven"}

    write_sidecar(art_root, HARBOR, DUTCH)
    away.rename(picture)
    rescan(client)

    speak(client, "nl")
    assert detail(client, HARBOR)["texts"]["title"]["language"] == "nl"
    assert described(client, HARBOR) == {"nl": "Schepen in de avond."}
    for name in NAMES:
        assert called(client, name) == {"nl": name}


def test_a_sidecar_that_is_nested_too_deeply_stops_no_scan(
    client: TestClient, art_root: Path
) -> None:
    hang(client, art_root, language="nl")
    (art_root / HARBOR).with_suffix(".json").write_text("[" * 200_000)

    rescan(client)

    assert client.get("/api/scan/status").json()["status"] == "completed"
    assert titled(client, HARBOR) == {"nl": "De haven"}


def test_a_late_sidecar_tells_nothing_new_and_is_not_reported(
    art_root: Path, client_factory: ClientFactory, caplog: pytest.LogCaptureFixture
) -> None:
    make_image(art_root / HARBOR, (10, 20, 30))
    with client_factory() as client:
        write_sidecar(art_root, HARBOR, {**DUTCH, "language": "Dutch"})
        with caplog.at_level(logging.WARNING):
            rescan(client)
        assert "the language" not in caplog.text
        write_sidecar(art_root, HARBOR, DUTCH)
        rescan(client)
        assert titled(client, HARBOR) == {"und": "Harbor"}
        assert detail(client, HARBOR)["tags"] == []


def test_a_language_that_is_none_is_reported_for_new_art(
    client: TestClient, art_root: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        hang(client, art_root, language="Dutch")
    assert "Ignoring the language of" in caplog.text
    assert "Harbor.json" in caplog.text


def test_a_corrected_language_replaces_what_the_curator_translated_into_it(
    client: TestClient, art_root: Path
) -> None:
    """The title was Dutch all along, and only its line said English."""
    hang(client, art_root, language="en")
    made = Text("De haven (vertaald)", CURATOR, made_from="en")
    give_texts(client, "title", HARBOR, en=Text("De haven", FILE), nl=made)

    write_sidecar(art_root, HARBOR, DUTCH)
    rescan(client)

    assert stored_texts(client, "title", HARBOR) == {"nl": Text("De haven", FILE)}


def test_a_title_below_that_of_a_match_follows_its_sidecar(
    client: TestClient, art_root: Path
) -> None:
    """There is room for it in the language that it turns out to be in."""
    hang(client, art_root, language="en")
    give_texts(client, "title", HARBOR, en=Text("The Harbor", WIKIDATA))
    give_texts(client, "file-title", HARBOR, en=Text("De haven", FILE))

    write_sidecar(art_root, HARBOR, DUTCH)
    rescan(client)

    assert titled(client, HARBOR) == {"en": "The Harbor", "nl": "De haven"}
    assert stored_texts(client, "file-title", HARBOR) == {}
