"""What Artwall tells a user, as a code with values that the browser makes words of.

codes.json lists every code with the names of its values, and an example of each, which
tells what kind of value it is. The codes stand in groups, so that the browser can have
the words of a group in a file of its own, and no two groups have the same code. A value
can be a code itself, such as why something could not be done. The browser's words have
the type of that list, so a code without words fails the type check. No code of a
release is ever removed or gets another meaning, because it can be stored:
tests/core/test_codes.py compares them.
"""

from __future__ import annotations

import json
from collections.abc import Set as AbstractSet
from functools import cache
from importlib import resources
from typing import Any, TypedDict, TypeVar

from fastapi import HTTPException


class ToldCode(TypedDict):
    """A code as an answer and the catalog have it."""

    code: str
    values: dict[str, Any]


@cache
def _groups() -> dict[str, dict[str, dict[str, object]]]:
    text = (
        resources.files(__package__).joinpath("codes.json").read_text(encoding="utf-8")
    )
    groups: dict[str, dict[str, dict[str, object]]] = json.loads(text)
    return groups


def codes_in(group: str) -> AbstractSet[str]:
    """Return the codes of one group."""
    return _groups()[group].keys()


@cache
def known_codes() -> dict[str, dict[str, object]]:
    """Return every code, with an example of each of its values."""
    codes: dict[str, dict[str, object]] = {}
    for group in _groups().values():
        if twice := codes.keys() & group.keys():
            raise ValueError(f"codes.json has {sorted(twice)} more than once")
        codes |= group
    return codes


def is_like(value: object, example: object) -> bool:
    """Tell whether a value is of the kind of its example, also inside lists and
    objects. The first thing in the example of a list stands for all, and a code in an
    example for any code of the list, with its own values."""
    match example:
        case bool():
            return isinstance(value, bool)
        case int() | float():
            return isinstance(value, int | float) and not isinstance(value, bool)
        case str():
            return isinstance(value, str)
        case [first, *_]:
            return isinstance(value, list) and all(is_like(one, first) for one in value)
        case {"code": str(), "values": dict()}:
            return _is_told(value)
        case dict():
            return (
                isinstance(value, dict)
                and value.keys() == example.keys()
                and all(is_like(value[name], one) for name, one in example.items())
            )
        case _:
            raise ValueError(f"{example!r} is no example of a value")


def _is_told(value: object) -> bool:
    match value:
        case {"code": str(code), "values": dict(values)}:
            return code in known_codes() and is_like(values, known_codes()[code])
        case _:
            return False


def told(code: str, /, **values: object) -> ToldCode:
    """Tell a code of the list, with the values that the list has for it.

    Raises ValueError for anything else, because the browser has no words for that.
    """
    if code not in known_codes():
        raise ValueError(f"codes.json has no code {code!r}")
    example = known_codes()[code]
    if not is_like(values, example):
        raise ValueError(f"The code {code!r} needs values as in {example}")
    return {"code": code, "values": dict(values)}


_Kept = TypeVar("_Kept")


def by_code(table: dict[str, _Kept]) -> dict[str, _Kept]:
    """Return what is kept for some codes. Raises ValueError for one that is not in the
    list, which would never be found."""
    if unknown := table.keys() - known_codes().keys():
        raise ValueError(f"codes.json has no codes {sorted(unknown)}")
    return table


class ToldError(Exception):
    """What went wrong somewhere without a request, for whoever tells a user of it."""

    def __init__(self, reason: ToldCode, for_the_log: str) -> None:
        super().__init__(for_the_log)
        self.reason = reason


def refused(status: int, code: str, /, **values: object) -> HTTPException:
    """Answer a request with why it was refused."""
    return HTTPException(status, detail=told(code, **values))
