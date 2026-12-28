"""Sentences that an earlier Artwall stored, and the codes that say the same now, for the
upgrades that turn one into the other.

Only a sentence that matches as a whole becomes a code. Any other stays as it is, because
nobody knows what it tells.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

from artwall.core.codes import ToldCode, is_like, known_codes

SECONDS_IN_A_MINUTE = 60


@dataclass(frozen=True)
class Known:
    """A sentence, and the code for it."""

    code: str
    pattern: str
    """What it looks like, with a group by the name of each value. A group that is not in
    the sentence stands for an empty value, such as a work without a title. One that is
    called minutes tells the seconds, and one that is called why is a sentence itself,
    unless the code has a text there."""
    fixed: Mapping[str, object] = field(default_factory=dict)
    """Values that the words tell without a group."""
    then_why: bool = False
    """The sentence goes on with a colon and why, which is a sentence itself."""
    any_name: bool = False
    """It starts with a name that can be anything, so it also matches what is another
    sentence after a name with a colon."""
    read: Callable[[str], object] | None = None
    """Reads a value that is no text, number, or list of names."""


class KnownSentences:
    """The sentences of one kind. The first one that matches counts."""

    def __init__(
        self, sentences: Iterable[Known], reasons: KnownSentences | None = None
    ) -> None:
        """Take the sentences that can stand as why in these, unless they are among
        these themselves."""
        self._known = [
            (one, re.compile(one.pattern, re.DOTALL), known_codes()[one.code])
            for one in sentences
        ]
        self._reasons = reasons or self

    @property
    def with_any_name(self) -> set[str]:
        """The codes of the sentences that start with any name."""
        return {one.code for one, _, _ in self._known if one.any_name}

    @property
    def codes(self) -> set[str]:
        """The codes that a sentence can become."""
        return {one.code for one, _, _ in self._known}

    def told(self, sentence: str) -> ToldCode | None:
        """Return the code for a sentence, or None when it is not a known one."""
        for one, pattern, example in self._known:
            found: list[ToldCode] = []
            for start, why in _parts(sentence) if one.then_why else [(sentence, None)]:
                match = pattern.fullmatch(start)
                if match is None:
                    continue
                values = self._values(one, {"why": why, **match.groupdict()}, example)
                if is_like(values, example):
                    found.append({"code": one.code, "values": values})
            if found:
                return min(found, key=self._doubt)
        return None

    def _doubt(self, read: ToldCode) -> int:
        """Tell how likely a sentence was split at the wrong colon. The first of the
        least doubtful ones counts."""
        values = read["values"]
        why = values.get("why")
        if not isinstance(why, dict) or why["code"] not in self._reasons.with_any_name:
            return 0
        # Why a source did not answer has the name of that source again.
        return 1 if why["values"].get("source") == values.get("source") else 2

    def _values(
        self, one: Known, said: dict[str, str | None], example: Mapping[str, object]
    ) -> dict[str, object]:
        """Return what a sentence says, by the kinds of the values that the code has."""
        values = dict(one.fixed)
        if minutes := said.get("minutes"):
            values["seconds"] = _number(minutes) * SECONDS_IN_A_MINUTE
        for name in example.keys() - values.keys():
            text = said.get(name) or ""
            values[name] = (
                one.read(text) if one.read else self._read(text, example[name])
            )
        return values

    def _read(self, text: str, example: object) -> object:
        match example:
            case int() | float():
                return _number(text)
            case list():
                return text.split(", ") if text else []
            case dict():
                return self._reasons.told(text)
            case _:
                return text


def _parts(sentence: str) -> list[tuple[str, str]]:
    """Return every way to read a sentence as one with why after a colon. A name in it
    can have a colon too."""
    return [
        (sentence[: colon.start()], sentence[colon.end() :])
        for colon in re.finditer(": ", sentence)
    ]


def _number(text: str) -> float:
    """Read a number as people write it. None of something is a word."""
    if text in ("", "no"):
        return 0
    number = float(text.replace(",", ""))
    return int(number) if number.is_integer() else number
