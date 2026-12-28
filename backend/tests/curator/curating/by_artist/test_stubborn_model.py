"""The worst case of saving: everything that Artwall asks about comes together, and the
model does nothing of what it is asked."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.asking_again import DOWN, STILL_SILENT
from support.by_artist import listing, saving_listed
from support.curating import curated, details, saving, searching
from support.fake_source import Museum
from support.fake_wikidata import Wikidata
from support.giving_up import refused_for_the_picture
from support.lookup_requests import add_museum
from support.scripted_model import Script, Turn
from support.title_search import searches

pytestmark = pytest.mark.usefixtures("nothing_to_go_by")


def test_a_model_that_is_stubborn_everywhere_is_done_after_four_saves(
    client: TestClient,
    scripts: list[Script],
    winter: str,
    wikidata: Wikidata,
    museum: Museum,
) -> None:
    """One source is silent, Artwall recognized the work, and the save has no style, no
    tags, and no reasons."""
    museum.answers["/search"] = DOWN
    add_museum(client, museum, per_minute=6_000)
    stubborn: Turn = saving(style=None, tags=None)
    script = Script(
        [
            searching("Sisley cold"),
            listing(like=winter),
            saving_listed(),  # Without a look at the pictures.
            stubborn,
            stubborn,
            stubborn,
            stubborn,
        ]
    )
    scripts.append(script)

    assert curated(client, winter)["result"] == "unable-to-match"

    not_looked, first, second, third, fourth = script.answers[2:]
    assert "Look at both pictures first" in not_looked["problem"]
    # All that is known is asked at once.
    assert refused_for_the_picture(first)
    assert "no style" in first["problem"]
    assert "tags that fit" in first["problem"]
    assert "asked Museum again, still without an answer" in str(first["changed"])
    # It is kept from then on, and asked once more for tags only.
    assert set(second) == {"saved", "tags_missing"}
    kept: dict[str, Any] = {"saved": "Kept. The details are saved once you are done."}
    assert third == fourth == kept
    # Its search, the one time that Artwall asks again, and none for the title of a work
    # that was recognized.
    assert museum.paths.count("/search") == 2
    assert "Winter Landscape" not in searches(wikidata)
    after = details(client, winter)
    assert (after["style"], after["tags"]) == (None, [])
    assert after["curators_notes"] == "Nothing clear."
    assert after["artwalls_notes"] == [
        told("curator-disagrees-without-reason", source="Wikidata"),
        STILL_SILENT,
    ]


def test_a_match_that_was_kept_stays_when_giving_it_up_is_refused(
    client: TestClient, scripts: list[Script], winter: str
) -> None:
    """A model that found the match, and then changes its mind without a reason."""

    def look(script: Script) -> list[tuple[str, dict[str, Any]]]:
        reference = script.answers[0]["works"][0]["reference"]
        return [
            ("look_at_picture", {"of": winter}),
            ("look_at_picture", {"of": reference}),
        ]

    script = Script([listing(like=winter), look, saving_listed(), saving()])
    scripts.append(script)

    assert curated(client, winter)["result"] == "curated"

    assert refused_for_the_picture(script.answers[-1])
