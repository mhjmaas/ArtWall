"""Which works of an artist are compared first: those with a title like the ones that
somebody gave the user's work, and not like what the Curator made of them."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from artwall.artworks.origins import CURATOR, FILE
from artwall.artworks.texts import Text
from support.by_artist import WRONG_TITLE, saving_listed
from support.curating import curated, saving
from support.fake_wikidata import Wikidata
from support.scripted_model import Script
from support.work_texts import give_texts


@pytest.mark.usefixtures("nothing_to_go_by")
def test_a_translation_does_not_go_first(
    client: TestClient, scripts: list[Script], wikidata: Wikidata, winter: str
) -> None:
    """The title of a sidecar does, also below the one that shows."""
    for number, label in ((0, "Frozen Meadow"), (15, "Bevroren Dorp")):
        labels = wikidata.items[f"Q{9_000 + number}"]["labels"]
        labels["en"] = {"language": "en", "value": label}
    given = {
        "en": Text("Frozen Meadow", CURATOR, made_from="nl"),
        "nl": Text("Bevroren dorp", FILE),
    }
    give_texts(client, "title", f"Seascapes/{WRONG_TITLE}.jpg", **given)
    listing = [("list_artist_works", {"artist": "Alfred Sisley"})]
    scripts.append(Script([listing, saving_listed(), saving()]))

    curated(client, winter)

    asked = [one["path"] for one in wikidata.requests if "FilePath" in one["path"]]
    [first] = [n for n, path in enumerate(asked) if path.endswith("Snow 15.jpg")]
    # Several are asked for at the same time.
    assert first < 3, asked
