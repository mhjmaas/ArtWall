"""That the server only tells codes of the list, also in what no other test runs."""

from __future__ import annotations

import ast
from pathlib import Path

import artwall
from artwall.core.codes import known_codes

ARTWALL = Path(artwall.__file__).parent
# Where the code stands in a call. Its values are named.
PLACES = {"told": 0, "refused": 1}


def wrong_calls(source: str) -> list[str]:
    """Return what is wrong with each telling of a code in a module, by its line.

    The code and the names of its values have to stand in the call itself.
    """
    tree = ast.parse(source)
    called = {
        name.asname or name.name: PLACES[name.name]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "artwall.core.codes"
        for name in node.names
        if name.name in PLACES
    }
    found = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in called
            and (wrong := _wrong_with(node, called[node.func.id]))
        ):
            found.append(f"{node.lineno}: {wrong}")
    return found


def _wrong_with(call: ast.Call, place: int) -> str | None:
    match call.args[place:]:
        case [ast.Constant(value=str(code))]:
            pass
        case _:
            return "the code is not written out"
    if code not in known_codes():
        return f"{code} is not in codes.json"
    names = {keyword.arg for keyword in call.keywords}
    wanted = known_codes()[code].keys()
    return None if names == wanted else f"{code} needs {sorted(wanted)}"


def test_every_code_that_the_server_tells_is_in_the_list() -> None:
    wrong = {
        str(path.relative_to(ARTWALL)): found
        for path in ARTWALL.rglob("*.py")
        if (found := wrong_calls(path.read_text(encoding="utf-8")))
    }
    assert wrong == {}


def test_a_mistake_is_noticed() -> None:
    source = """
from artwall.core.codes import refused as no, told
told("folder-not-there", folder=name)
told("folder-not-ther", folder=name)
no(404, "folder-not-there", path=name)
no(404, code)
told("folder-not-there", **values)
"""
    assert wrong_calls(source) == [
        "4: folder-not-ther is not in codes.json",
        "5: folder-not-there needs ['folder']",
        "6: the code is not written out",
        "7: folder-not-there needs ['folder']",
    ]
    assert wrong_calls("def told(x): ...\ntold('anything')") == []
