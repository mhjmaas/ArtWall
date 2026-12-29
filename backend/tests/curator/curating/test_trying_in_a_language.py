"""Trying the Curator out in another language than Artwall is in: what the report tells
of the texts, and that nothing of the user's changes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.trial_folders import FOLDER
from artwall.curator.curating.trying import main
from support.artist_names import catalog_of
from support.curating import choosing_each, saving, searching
from support.curating_in_dutch import (
    DUTCH,
    DUTCH_NOTES,
    ENGLISH,
    ENGLISH_NOTES,
    matching,
)
from support.evidence import request_of
from support.language_requests import language, speak
from support.scripted_model import Script
from support.trying import try_in


def row(page: str, name: str) -> str:
    """Return the cells of a row about the work, as text."""
    [found] = re.findall(rf"<tr[^>]*><th>{name}</th>(.*?)</tr>", page)
    return " | ".join(re.sub("<[^>]+>", "", cell) for cell in found.split("</td>"))


def everything(client: TestClient) -> list[str]:
    """Return the whole catalog, with the queue and the language."""
    with catalog_of(client) as connection:
        return list(connection.iterdump())


def test_a_trial_in_dutch_changes_neither_the_catalog_nor_the_language(
    client: TestClient, scripts: list[Script]
) -> None:
    """With works that wait for the Curator, and with new names and lists."""
    queue = client.get("/api/curator/queue").json()
    before, spoken = everything(client), language(client)
    data_dir: Path = client.app.state.settings.data_dir  # type: ignore[attr-defined]
    given = {
        "title": "De haven",
        "artist_name": "Paul Signac in het Nederlands",
        "new_tags": ["kade: Waar boten liggen."],
    }
    scripts.extend(Script([searching("Signac"), matching(**given)]) for _ in range(3))

    page = try_in(client, works=3)

    assert scripts == []
    assert "The Curator wrote in Dutch." in page
    assert everything(client) == before
    assert language(client) == spoken
    assert spoken["chosen"] == "en"
    assert client.get("/api/curator/queue").json() == queue
    # The copy that it read is gone.
    assert [path.suffix for path in (data_dir / FOLDER).iterdir()] == [".html"]


def test_the_curator_works_as_if_artwall_were_in_the_language(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    script = Script([searching("Signac"), matching()])
    scripts.append(script)

    try_in(signac_only)

    assert "in Dutch, also when what you read is in another" in str(
        script.instructions[0]
    )
    assert '"name": "haven"' in request_of(script)


def test_without_a_language_it_is_that_of_artwall(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    speak(signac_only, "nl")
    scripts.append(Script([searching("Signac"), matching()]))
    assert "The Curator wrote in Dutch." in try_in(signac_only, None)
    speak(signac_only, "en")
    scripts.append(Script([searching("Signac"), matching(ENGLISH, ENGLISH_NOTES)]))
    assert "The Curator wrote in English." in try_in(signac_only, None)


def test_each_text_tells_who_gave_it(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    given = matching(title="De haven", artist_name="Paul Signac")
    scripts.append(Script([searching("Signac"), given, given]))

    page = try_in(signac_only)

    assert "| De haven | Translated by the Curator" in row(page, "Title")
    assert "| Paul Signac | " in row(page, "Artist")
    assert f"| {DUTCH} | Written by the Curator" in row(page, "Description")
    assert '<td class="new" lang="nl">De haven' in page


def test_a_title_that_the_curator_kept_says_so(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    scripts.append(Script([searching("Signac"), matching()]))
    assert "| La Rochelle | Kept by the Curator" in row(try_in(signac_only), "Title")


def test_a_title_of_a_source_or_of_the_file_says_so(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    english = matching(ENGLISH, ENGLISH_NOTES, title=None, artist_name=None)
    scripts.append(Script([searching("Signac"), english]))
    assert "| La Rochelle | From Museum 1" in row(try_in(signac_only, "en"), "Title")

    nothing = saving(notes="No result is clearly yours.", title_language=None)
    scripts.append(Script([nothing, nothing]))
    assert "From the file" in row(try_in(signac_only, "en"), "Title")


def test_it_counts_the_texts_that_had_to_be_written_again(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    """Both came in English at first, and the description did so again."""
    turns = [
        searching("Signac"),
        matching(ENGLISH, ENGLISH_NOTES),
        matching(ENGLISH, DUTCH_NOTES),
    ]
    scripts.append(Script(turns))

    page = try_in(signac_only)

    assert "2 had to be written again, 1 still came in another language" in page
    assert "Written by the Curator, in English" in row(page, "Description")
    assert "<td>2</td><td>1</td>" in page


def test_a_good_run_counts_nothing(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    scripts.append(Script([searching("Signac"), matching()]))
    page = try_in(signac_only)
    assert "0 had to be written again, 0 still came in another language" in page


def test_a_work_has_a_mark_for_its_match_and_one_for_its_language(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    scripts.append(Script([searching("Signac"), matching()]))
    page = try_in(signac_only)
    names = re.findall(r'type="radio" name="([^"]+)"', page)
    assert names == ["way0-work0-match"] * 2 + ["way0-work0-language"] * 2


def test_a_report_of_before_stays_as_it_is(
    signac_only: TestClient, scripts: list[Script]
) -> None:
    data_dir: Path = signac_only.app.state.settings.data_dir  # type: ignore[attr-defined]
    earlier = data_dir / FOLDER / "trial-2026-12-01-120000.html"
    earlier.parent.mkdir()
    earlier.write_text("<!DOCTYPE html><title>Curator trial</title>")
    scripts.append(choosing_each())

    try_in(signac_only)

    assert earlier.read_text() == "<!DOCTYPE html><title>Curator trial</title>"


def test_the_command_knows_the_languages(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--language", "xx"])
    assert "invalid choice: 'xx'" in capsys.readouterr().err
