"""The command: `pnpm run translations nl`. docs/languages/README.md tells how it is
used."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from scripts.translations import spreadsheet
from scripts.translations.reading import ReadTexts, answer_in, answers_in, rows_of
from scripts.translations.texts import ROOT, NoTranslationError, Text, all_texts


def _counted(count: int, one: str, other: str) -> str:
    return f"{count or 'No'} {one if count < 2 else other}"


def make(language: str, path: Path) -> None:
    """Write the spreadsheet, but never over answers that somebody gave in it."""
    if path.exists() and any(map(answer_in, spreadsheet.read(path))):
        raise spreadsheet.SpreadsheetError(
            f"{path} has answers. Read them with --answers, and then move it away, or"
            " name another file with --to."
        )
    texts = all_texts(language)
    read = ReadTexts(language)
    spreadsheet.write(path, f"Artwall {language}", rows_of(texts, read))
    unread = sum(text not in read for text in texts)
    print(f"{path} has {len(texts)} rows. Nobody has read {unread} of them yet.")


def take_answers(language: str, path: Path) -> None:
    """Tell which rows have an answer, and mark the others as read."""
    rows = spreadsheet.read(path)
    texts = all_texts(language)
    answers = answers_in(rows, texts)
    read = ReadTexts(language)
    for text in answers.good:
        read.add(text)
    for text, _ in answers.better:
        read.remove(text)
    read.save(texts)

    count = len(answers.better)
    print(_counted(count, "row has an answer", "rows have an answer") + ".")
    for text, better in answers.better:
        _print_answer(text, better)
    count = len(answers.good)
    print(_counted(count, "row is", "rows are") + " marked as read.")
    if answers.changed:
        count = len(answers.changed)
        print(
            f"{_counted(count, 'row', 'rows')} changed since the spreadsheet was"
            " made, and nobody read them as they are now:"
        )
        for message in answers.changed:
            print(f"  {message}")


def _print_answer(text: Text, better: str) -> None:
    print(f"\n  {text.message}")
    for name, words in (
        ("English", text.english),
        ("Now", text.translation),
        ("Better", better),
    ):
        lines = words.replace("\n", "\n" + " " * 13)
        print(f"    {name + ':':<9}{lines}")
    print()


def main() -> int:
    """Run the command, and return its exit code."""
    parser = argparse.ArgumentParser(
        prog="pnpm run translations",
        description="Make a spreadsheet for reading a translation.",
    )
    parser.add_argument("language", help="the code of the language, such as nl")
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--to", type=Path, help="the file to make")
    task.add_argument(
        "--answers",
        type=Path,
        help="a spreadsheet that somebody read: tell its answers, and mark the rest"
        " as read",
    )
    arguments = parser.parse_args()
    language = arguments.language
    try:
        if arguments.answers:
            take_answers(language, arguments.answers)
        else:
            made = ROOT / "translations" / f"{language}.xlsx"
            make(language, arguments.to or made)
    except (NoTranslationError, spreadsheet.SpreadsheetError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
