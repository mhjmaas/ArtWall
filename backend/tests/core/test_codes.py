"""The codes that Artwall tells a user something with."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from artwall import __version__
from artwall.core import codes
from artwall.core.codes import by_code, is_like, known_codes, told
from support.recorded_codes import Codes, recorded

# The last release that told everything in sentences.
WITHOUT_CODES = "0.5.2"


def broken(released: Codes, now: Codes) -> dict[str, str]:
    """Return what is wrong now with each code that a release had."""
    found = {}
    for code, values in released.items():
        if code not in now:
            found[code] = "is gone"
        elif not (is_like(now[code], values) and is_like(values, now[code])):
            found[code] = "has other values"
    return found


def test_every_code_of_a_release_is_there_with_the_same_values() -> None:
    """A catalog can have it, so it stays, and a new meaning needs a new code."""
    now = known_codes()
    assert {version: broken(then, now) for version, then in recorded().items()} == {
        version: {} for version in recorded()
    }


def test_the_codes_of_this_version_were_recorded() -> None:
    """See docs/agents/releasing.md."""
    assert __version__ in {WITHOUT_CODES, *recorded()}


def test_a_code_that_is_gone_or_has_other_values_is_noticed() -> None:
    released: Codes = {
        "kept": {"most": 200},
        "gone": {},
        "renamed": {"most": 200},
        "of-another-kind": {"most": 200},
        "with-one-more": {},
        "with-other-things-in-it": {"names": ["Klimt"]},
    }
    now: Codes = {
        "kept": {"most": 10},
        "renamed": {"at-most": 200},
        "of-another-kind": {"most": "200"},
        "with-one-more": {"most": 200},
        "with-other-things-in-it": {"names": [{"name": "Klimt"}]},
        "new": {},
    }

    assert broken(released, now) == {
        "gone": "is gone",
        "renamed": "has other values",
        "of-another-kind": "has other values",
        "with-one-more": "has other values",
        "with-other-things-in-it": "has other values",
    }


def test_no_code_is_in_the_list_twice() -> None:
    """Also not within a group, where the later one would silently win."""

    def once(pairs: list[tuple[str, object]]) -> dict[str, object]:
        names = [name for name, _ in pairs]
        assert len(names) == len(set(names)), names
        return dict(pairs)

    text = Path(codes.__file__).with_name("codes.json").read_text(encoding="utf-8")
    json.loads(text, object_pairs_hook=once)


def test_every_example_tells_its_kind() -> None:
    """An empty list, for one, does not."""
    for code, example in known_codes().items():
        assert is_like(example, example), code


@pytest.mark.parametrize(
    ("value", "example", "alike"),
    [
        (["Klimt", "Monet"], ["Degas"], True),
        ([], ["Degas"], True),
        ([{"n": 1}], ["Degas"], False),
        (["Klimt", 2], ["Degas"], False),
        ([{"name": "Klimt", "works": 1.5}], [{"name": "Degas", "works": 2}], True),
        ([{"name": "Klimt"}], [{"name": "Degas", "works": 2}], False),
        (True, 1, False),
        (1, True, False),
        (None, "Degas", False),
    ],
)
def test_a_value_is_of_the_kind_of_its_example_all_the_way_down(
    value: object, example: object, alike: bool
) -> None:
    assert is_like(value, example) is alike


def test_a_code_is_told_with_its_values() -> None:
    assert told("folder-not-there", folder="Prints") == {
        "code": "folder-not-there",
        "values": {"folder": "Prints"},
    }


@pytest.mark.parametrize(
    ("why", "accepted"),
    [
        ({"code": "folder-not-there", "values": {"folder": "Prints"}}, True),
        ({"code": "no-model", "values": {}}, True),
        ({"code": "folder-not-there", "values": {}}, False),
        ({"code": "no-such-code", "values": {}}, False),
        ({"code": ["no-model"], "values": {}}, False),
        ("Prints is not there.", False),
    ],
)
def test_a_value_can_be_any_other_code_with_its_own_values(
    why: object, accepted: bool
) -> None:
    example = {"source": "Museum", "why": {"code": "no-model", "values": {}}}
    assert is_like({"source": "Tate", "why": why}, example) is accepted


@pytest.mark.parametrize(
    ("code", "values"),
    [
        ("no-such-code", {}),
        ("folder-not-there", {}),
        ("folder-not-there", {"folder": 1}),
        ("folder-not-there", {"folder": "Prints", "kind": "art"}),
    ],
)
def test_only_what_the_browser_has_words_for_can_be_told(
    code: str, values: dict[str, object]
) -> None:
    with pytest.raises(ValueError, match=code):
        told(code, **values)


def test_a_table_by_code_only_has_codes_of_the_list() -> None:
    assert by_code({"folder-not-there": 404}) == {"folder-not-there": 404}
    with pytest.raises(ValueError, match="folder-not-ther"):
        by_code({"folder-not-ther": 404})
