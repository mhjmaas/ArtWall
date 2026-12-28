"""The spreadsheet with all translations, for somebody who reads them. Not in a browser:
these run the command as a developer does, on the real messages."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from support.spreadsheets import Row, rows_in, save_elsewhere

ROOT = Path(__file__).parents[2]
FOLDERS = "frontend/src/features/folders"


def run(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scripts.translations", *arguments],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=50,
        check=False,
    )


def made(root: Path) -> dict[str, Row]:
    """Make the spreadsheet, and return its rows by their messages."""
    path = root / "made.xlsx"
    path.unlink(missing_ok=True)
    ran = run(root, "nl", "--to", str(path))
    assert ran.returncode == 0, ran.stderr
    rows = rows_in(path)
    by_message = {row["Message"]: row for row in rows}
    assert len(by_message) == len(rows), "a message is in it more than once"
    return by_message


def answer(root: Path, rows: list[Row]) -> str:
    """Hand in a spreadsheet that somebody read, and return what the command tells."""
    path = root / "answered.xlsx"
    save_elsewhere(path, rows)
    ran = run(root, "nl", "--answers", str(path))
    assert ran.returncode == 0, ran.stderr
    return ran.stdout


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text("utf-8")
    assert old in text
    path.write_text(text.replace(old, new), "utf-8")


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A copy of what the command reads, to change something in it."""
    root = tmp_path / "checkout"
    for name in (
        "scripts/translations",
        "frontend/src",
        "home_assistant/translations",
        "docs/languages",
    ):
        shutil.copytree(ROOT / name, root / name)
    for name in (
        "scripts/frontend-modules.mjs",
        "frontend/package.json",
        "frontend/tsconfig.json",
        "frontend/vite.config.ts",
        "backend/src/artwall/core/codes.json",
    ):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, root / name)
    (root / "frontend/node_modules").symlink_to(ROOT / "frontend/node_modules")
    shutil.rmtree(root / "docs/languages/read", ignore_errors=True)
    return root


def test_every_message_has_a_row_with_both_languages_and_its_place(
    tmp_path: Path,
) -> None:
    rows = made_from_the_real_ones(tmp_path)

    plain = rows["features/folders: part.hint"]
    assert plain["Where"] == "Folders › part › hint"
    assert plain["About"] == "How Settings and the first-time setup show the folders."
    assert plain["English"] == "A folder follows the one around it until you mark it."
    assert plain["Translation"] == (
        "Een map volgt de map eromheen, tot je hem zelf markeert."
    )
    assert plain["Better one"] == ""

    # With values, also of a code of the server, whose reason is in the same language.
    exists = rows["lib/language/codes: saved-searches.saved-search-exists"]
    assert exists["English"] == "A saved search named “Evening” exists already."
    assert "“Evening”" in exists["Translation"]
    why = rows["lib/language/codes: curator-failures.source-not-searched"]
    assert why["Translation"] == (
        "Kon niet zoeken in Wikidata: Wikidata deed te lang over een antwoord."
    )

    # The comment above a code, or above its group.
    then = rows["lib/language/codes: curator-reasons.source-off-then"]
    assert then["About"] == "Only in steps from before 0.4.0."
    now = rows["lib/language/codes: curator-now.saving-details"]
    assert now["About"] == "What the Curator does right now."

    # Two values of a message differ, so that a reader sees which one is where.
    combine = rows["features/lists: questions.combine"]
    assert combine["English"].startswith(
        "Combine “Evening” with “Evening 2”?\n12 works"
    )
    assert combine["Translation"].startswith("“Evening” samenvoegen met “Evening 2”?")

    # One for each form that a number needs, and no more.
    works = {
        message: (row["English"], row["Translation"])
        for message, row in rows.items()
        if message.startswith("lib/language: works")
    }
    assert works == {
        "lib/language: works": ("12 works", "12 werken"),
        "lib/language: works (count: 1)": ("1 work", "1 werk"),
    }

    # With a link in it, and one with a heading.
    assert rows["features/lookup: noSource"]["English"] == (
        "No source is switched on. Turn one on under Metadata sources."
    )
    assert rows["lib/language/codes: sending.frame-asleep"]["English"] == (
        "This Frame is asleep\nTurn it on with the remote, and try again."
    )

    options = rows["home_assistant/translations: configuration.art_folder.name"]
    assert (options["English"], options["Translation"]) == ("Art folder", "Kunstmap")


def test_the_starter_lists_have_a_row_for_each_name_and_each_sentence(
    tmp_path: Path,
) -> None:
    rows = made_from_the_real_ones(tmp_path)

    name = rows["starter lists: styles.Baroque.name"]
    assert (name["English"], name["Translation"]) == ("Baroque", "Barok")
    assert name["Where"] == "Starter lists › styles › Baroque › name"
    assert name["About"] == "A name in the list of styles."
    sentence = rows["starter lists: tags.harbour.sentence"]
    assert sentence["Translation"] == (
        "Schepen aan een kade, een haven of een havenstad."
    )
    assert sentence["About"] == "What belongs in the tag “harbour”, in Settings."
    of_lists = [one for one in rows if one.startswith("starter lists: ")]
    assert len(of_lists) == 2 * (43 + 59)


def made_from_the_real_ones(tmp_path: Path) -> dict[str, Row]:
    path = tmp_path / "nl.xlsx"
    ran = run(ROOT, "nl", "--to", str(path))
    assert ran.returncode == 0, ran.stderr
    rows = rows_in(path)
    assert all(row["English"] and row["Translation"] for row in rows)
    by_message = {row["Message"]: row for row in rows}
    assert len(by_message) == len(rows), "a message is in it more than once"
    return by_message


def test_a_message_is_unread_until_somebody_read_it_as_it_is_now(
    checkout: Path,
) -> None:
    rows = made(checkout)
    assert {row["Read"] for row in rows.values()} == {"Not yet"}

    # The reader took one out, and has a better one for another.
    left_out = rows.pop("features/folders: list")
    rows["features/folders: loading"]["Better one"] = "Mappen laden…"
    told = answer(checkout, list(rows.values()))
    assert "1 row has an answer" in told
    assert "features/folders: loading" in told
    assert "Mappen laden…" in told

    # Somebody changes both languages, adds a message, and puts the answer back.
    en, nl = checkout / FOLDERS / "en.ts", checkout / FOLDERS / "nl.ts"
    replace(en, "What is in each folder", "What each folder holds")
    replace(nl, 'loading: "', 'fresh: (name) => `Vers: ${name}`,\n  loading: "')
    replace(
        en,
        'loading: "',
        'fresh: (name: string) => `Fresh: ${name}`,\n  loading: "',
    )
    old = left_out["Translation"]
    now = rows["features/folders: loading"]["Translation"]
    replace(nl, f'"{now}"', '"Mappen laden…"')
    changed = rows["features/folders: part.note"]["Translation"]
    replace(nl, changed, "Wat kunst is, en wat niet, zeg jij")

    after = made(checkout)
    unread = {message for message, row in after.items() if row["Read"] == "Not yet"}
    assert unread == {
        "features/folders: list",
        "features/folders: loading",
        "features/folders: part.title",
        "features/folders: part.note",
        "features/folders: fresh",
    }
    assert after["features/folders: list"]["Translation"] == old
    assert after["features/folders: fresh"]["English"].startswith("Fresh: ")

    # Whoever gave the answer has read it, and nobody read the changed ones.
    told = answer(checkout, list(rows.values()))
    assert "No row has an answer" in told
    assert "2 rows changed since" in told
    assert made(checkout)["features/folders: loading"]["Read"] == "Yes"


def test_answers_that_nobody_handed_in_are_not_written_over(checkout: Path) -> None:
    path = checkout / "made.xlsx"
    rows = made(checkout)
    first = next(iter(rows.values()))
    save_elsewhere(path, [{**first, "Better one": "Beter"}])

    ran = run(checkout, "nl", "--to", str(path))

    assert ran.returncode == 1
    assert "has answers" in ran.stderr
    save_elsewhere(path, [first])
    assert run(checkout, "nl", "--to", str(path)).returncode == 0


def test_a_message_that_fails_is_told(checkout: Path) -> None:
    replace(
        checkout / FOLDERS / "nl.ts",
        "artRoot: (path) =>",
        'artRoot: (path) => { throw new Error("no root"); }, unused: (path: string) =>',
    )

    ran = run(checkout, "nl", "--to", str(checkout / "made.xlsx"))

    assert ran.returncode == 0
    assert "features/folders: artRoot" in ran.stderr
    assert "no root" in ran.stderr


def test_a_language_without_a_translation_gets_a_clear_message(
    checkout: Path,
) -> None:
    missing = run(checkout, "fi")
    assert missing.returncode == 1
    assert "no translation in “fi”" in missing.stderr
    assert "nl" in missing.stderr

    itself = run(checkout, "en")
    assert itself.returncode == 1
    assert "English" in itself.stderr

    # A language for tests has messages, and no page about how it is written.
    (checkout / "docs/languages/nl.md").unlink()
    for_tests = run(checkout, "nl")
    assert for_tests.returncode == 1
    assert "docs/languages/nl.md" in for_tests.stderr

    no_file = run(checkout, "nl", "--answers", "not-there.xlsx")
    assert no_file.returncode == 1
    folder = run(checkout, "nl", "--answers", str(checkout))
    assert folder.returncode == 1
    for ran in (missing, itself, for_tests, no_file, folder):
        assert "Traceback" not in ran.stderr
