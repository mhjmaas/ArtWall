"""Every text of Artwall in English and in one other language, from where it is kept."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from artwall.artworks.starter_lists import starter_entries
from artwall.languages.offered import OFFERED

ROOT = Path(__file__).parents[2]
LANGUAGE_PAGES = ROOT / "docs" / "languages"
APP_TRANSLATIONS = ROOT / "home_assistant" / "translations"
MESSAGES = Path(__file__).with_name("messages.mjs")


class NoTranslationError(Exception):
    """There is no translation to read, with words for whoever asked for it."""


@dataclass(frozen=True)
class Text:
    """One row of the spreadsheet."""

    # The folder and the name of the message, with the values of its form.
    message: str
    where: str
    about: str
    english: str
    translation: str
    # Changes when somebody has to read it again.
    version: str


def version_of(*texts: str) -> str:
    """Return a short name for texts as they are now."""
    return hashlib.sha256("\0".join(texts).encode()).hexdigest()[:12]


def _in_words(name: str) -> str:
    """Turn a name in the code into words, as in "first setup" and "no source"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).replace("-", " ").lower()


def _where(place: str, path: str, form: str) -> str:
    """Tell where a message is without the names of folders that say nothing, as in
    "Folders › part › hint"."""
    unsaid = {"features", "lib", "language"}
    folders = [part for part in place.split("/") if part not in unsaid] or ["shared"]
    parts = [_in_words(part) for part in [*folders, *path.split(".")] if part]
    where = " › ".join(parts)
    return f"{where[:1].upper()}{where[1:]}" + (f" ({form})" if form else "")


@cache
def _messages(language: str) -> dict[str, Any]:
    """Ask Node for the languages, and for the messages of the browser in one of them.
    There are none in a language that Artwall does not have."""
    ran = subprocess.run(
        ["node", str(MESSAGES), language],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if ran.returncode != 0:
        raise NoTranslationError(f"The messages could not be read.\n{ran.stderr}")
    # What it had to leave out.
    print(ran.stderr, end="", file=sys.stderr)
    return json.loads(ran.stdout)


def interface(language: str) -> Iterator[Text]:
    """List the messages of the browser, also those for the codes of the server."""
    for message in _messages(language)["messages"]:
        place, path = message["where"].split(": ", maxsplit=1)
        form = message["form"]
        yield Text(
            message=message["where"] + (f" ({form})" if form else ""),
            where=_where(place, path, form),
            about=message["about"],
            english=message["english"],
            translation=message["translation"],
            version=version_of(*message["own"]),
        )


def options_page(language: str) -> Iterator[Text]:
    """List the texts of the app's options in Home Assistant."""
    english, translated = (
        dict(
            _leaves(
                yaml.safe_load((APP_TRANSLATIONS / f"{one}.yaml").read_text("utf-8"))
            )
        )
        for one in ("en", language)
    )
    for path, text in english.items():
        translation = translated.get(path, "")
        yield Text(
            message=f"home_assistant/translations: {path}",
            where=_where("home-assistant", path.replace("_", "-"), ""),
            about="The app’s Configuration tab in Home Assistant.",
            english=text,
            translation=translation,
            version=version_of(text, translation),
        )


def _leaves(words: Mapping[str, Any], path: str = "") -> Iterator[tuple[str, str]]:
    for name, value in words.items():
        if isinstance(value, Mapping):
            yield from _leaves(value, f"{path}{name}.")
        else:
            yield f"{path}{name}", str(value)


def starter_lists(language: str) -> Iterator[Text]:
    """List the names of the starter styles and tags, and what belongs in each."""
    # Only for a language that Artwall offers. One for tests has none.
    if language not in OFFERED:
        return
    for list_name, entries in starter_entries().items():
        plural = f"{list_name}s"
        for one in entries:
            for part, about, texts in (
                ("name", f"A name in the list of {plural}.", one.names),
                (
                    "sentence",
                    f"What belongs in the {list_name} “{one.id}”, in Settings.",
                    one.sentences,
                ),
            ):
                yield Text(
                    message=f"starter lists: {plural}.{one.id}.{part}",
                    where=f"Starter lists › {plural} › {one.id} › {part}",
                    about=about,
                    english=texts["en"],
                    translation=texts[language],
                    version=version_of(texts["en"], texts[language]),
                )


# Each part of Artwall that has texts of its own, in the order of the spreadsheet.
PARTS: tuple[Callable[[str], Iterator[Text]], ...] = (
    interface,
    starter_lists,
    options_page,
)


def _check(language: str) -> None:
    if language == "en":
        raise NoTranslationError(
            "English is what the others are translated from. Name another language."
        )
    others = [one for one in _messages(language)["languages"] if one != "en"]
    if language not in others:
        raise NoTranslationError(
            f"There is no translation in “{language}”. Artwall has: {', '.join(others)}."
        )
    for needed in (
        LANGUAGE_PAGES / f"{language}.md",
        APP_TRANSLATIONS / f"{language}.yaml",
    ):
        if not needed.is_file():
            raise NoTranslationError(
                f"“{language}” is a language for tests, or is not complete yet: there"
                f" is no {needed.relative_to(ROOT)}."
            )


def all_texts(language: str) -> list[Text]:
    """List every text of Artwall once, or tell why there is no such translation."""
    _check(language)
    return [text for part in PARTS for text in part(language)]
