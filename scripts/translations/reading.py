"""Which texts somebody has read, and what their answers in a spreadsheet change."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from scripts.translations.spreadsheet import NOT_READ, Row
from scripts.translations.texts import LANGUAGE_PAGES, Text


class ReadTexts:
    """The texts that somebody has read, with the version of each that they read. They
    are kept in the repository, so that whoever makes the next spreadsheet has them."""

    def __init__(self, language: str) -> None:
        self.path: Path = LANGUAGE_PAGES / "read" / f"{language}.json"
        self._versions: dict[str, str] = (
            json.loads(self.path.read_text("utf-8")) if self.path.is_file() else {}
        )

    def __contains__(self, text: Text) -> bool:
        return self._versions.get(text.message) == text.version

    def add(self, text: Text) -> None:
        """Remember that somebody read a text as it is now."""
        self._versions[text.message] = text.version

    def remove(self, text: Text) -> None:
        """Forget that somebody read a text."""
        self._versions.pop(text.message, None)

    def save(self, texts: list[Text]) -> None:
        """Keep what was read of the texts that there are still."""
        there = {text.message for text in texts}
        kept = {
            message: version
            for message, version in sorted(self._versions.items())
            if message in there
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        words = json.dumps(kept, ensure_ascii=False, indent=2)
        self.path.write_text(f"{words}\n", "utf-8")


def rows_of(texts: list[Text], read: ReadTexts) -> list[Row]:
    """Make the rows of the spreadsheet, without any answers."""
    return [
        Row(
            read="Yes" if text in read else NOT_READ,
            where=text.where,
            about=text.about,
            english=text.english,
            translation=text.translation,
            answer="",
            message=text.message,
            version=text.version,
        )
        for text in texts
    ]


@dataclass
class Answers:
    """What somebody who read the spreadsheet left in it."""

    # Texts with a better one, which has to be put in.
    better: list[tuple[Text, str]] = field(default_factory=list)
    # Read, and good as they are now.
    good: list[Text] = field(default_factory=list)
    # Messages that are gone or say something else since the spreadsheet was made.
    changed: list[str] = field(default_factory=list)


def _said(text: str) -> str:
    """A text without what programs change of it when they save it."""
    return "\n".join(line.strip() for line in text.strip().splitlines())


def answer_in(row: Row) -> str:
    """Return the better translation in a row, or nothing."""
    return _said(row.answer)


def answers_in(rows: list[Row], texts: list[Text]) -> Answers:
    """Compare what somebody read with the texts as they are now."""
    now = {text.message: text for text in texts}
    answers = Answers()
    for row in rows:
        message = row.message
        text = now.get(message)
        better = answer_in(row)
        if text is None:
            answers.changed.append(message)
            continue
        is_same_english = _said(row.english) == _said(text.english)
        if better:
            if better == _said(text.translation) and is_same_english:
                # It was put in already, and whoever wrote it has read it.
                answers.good.append(text)
            else:
                answers.better.append((text, better))
        elif row.version != text.version:
            answers.changed.append(message)
        elif _said(row.translation) != _said(text.translation):
            # Written over the translation, and not beside it.
            answers.better.append((text, _said(row.translation)))
        else:
            answers.good.append(text)
    return answers
