"""Reading works of The Met, which only shares the pictures in the public domain."""

from __future__ import annotations

from typing import Any

import pytest

from artwall.lookup.search import read_result
from support.fake_museums import CHICAGO, THE_MET

LES_SABLES = {
    "objectID": 459712,
    "isPublicDomain": False,
    "primaryImage": "",
    "primaryImageSmall": "",
    "title": "View of Les Sables d'Olonne",
    "artistDisplayName": "Paul Signac",
    "objectURL": "https://www.metmuseum.org/art/collection/search/459712",
}
"""As The Met answered on 2026-12-23, with fewer fields."""
ADDRESS = "https://images.metmuseum.org/CRDImages/ep/web-large/DP-42549-001.jpg"


def test_a_work_with_rights_says_that_its_picture_is_not_shared() -> None:
    found = read_result(THE_MET, LES_SABLES)
    assert (found.picture, found.picture_not_shared) == (None, True)
    assert found.link == "https://www.metmuseum.org/art/collection/search/459712"


@pytest.mark.parametrize(
    "changes",
    [
        {"isPublicDomain": True},
        {"isPublicDomain": None},
        {"primaryImageSmall": ADDRESS},
        {"isPublicDomain": True, "primaryImageSmall": ADDRESS},
    ],
    ids=["free but no picture", "not told", "shared anyway", "free"],
)
def test_any_other_work_does_not_say_so(changes: dict[str, Any]) -> None:
    found = read_result(THE_MET, {**LES_SABLES, **changes})
    assert found.picture == (changes.get("primaryImageSmall") or None)
    assert found.picture_not_shared is False


def test_only_the_met_is_read_so() -> None:
    assert read_result(CHICAGO, LES_SABLES).picture_not_shared is False
