"""The language that a sidecar tells of its texts, for new artwork."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from support.client import ClientFactory
from support.edit_requests import detail
from support.files import make_image
from support.language_requests import language, speak
from support.pictures_to_add import mark
from support.sidecars import DUTCH, HARBOR, called, write_sidecar
from support.work_texts import described, titled


def test_a_sidecar_tells_the_language_of_all_its_texts(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """They show in Dutch, and in English for want of anything else. Nothing of them is
    missing in Dutch."""
    make_image(art_root / HARBOR, (10, 20, 30))
    write_sidecar(art_root, HARBOR, DUTCH)

    with client_factory() as client:
        mark(client, "Albums", "art")
        for chosen in ("en", "nl"):
            speak(client, chosen)
            work = detail(client, HARBOR)
            assert {name: work[name] for name in DUTCH if name != "language"} == {
                name: text for name, text in DUTCH.items() if name != "language"
            }
            for part in ("title", "description"):
                assert work["texts"][part]["language"] == "nl"
                assert work["texts"][part]["missing"] is (chosen == "en")
        assert language(client)["works_lacking"] == 0
        for name in ("Jeroen van Aken", "schepen", "Zeegezichten"):
            assert called(client, name) == {"nl": name}


@pytest.mark.parametrize(
    ("told", "expected"),
    [
        ("nl-BE", "nl"),
        (" NL ", "nl"),
        ("de", "de"),
        ("nds", "nds"),
        ("xx", "und"),
        ("und", "und"),
        ("mul", "und"),
        ("Dutch", "und"),
        ("", "und"),
        (42, "und"),
        (["nl"], "und"),
        (None, "und"),
    ],
)
def test_only_the_code_of_a_language_counts_and_the_rest_is_read_all_the_same(
    art_root: Path, client_factory: ClientFactory, told: object, expected: str
) -> None:
    make_image(art_root / HARBOR, (10, 20, 30))
    write_sidecar(art_root, HARBOR, {**DUTCH, "language": told, "year": 1889})

    with client_factory() as client:
        work = detail(client, HARBOR)

        assert (work["title"], work["year"]) == ("De haven", 1889)
        assert titled(client, HARBOR) == {expected: "De haven"}
        assert described(client, HARBOR) == {expected: "Schepen in de avond."}
        for name in ("Jeroen van Aken", "schepen", "Zeegezichten"):
            assert called(client, name) == {expected: name}


def test_what_stands_in_the_picture_has_no_language_beside_a_sidecar(
    art_root: Path, client_factory: ClientFactory
) -> None:
    picture = "Albums/Metadata.tiff"
    exif = Image.Exif()
    exif[270], exif[315] = "Harbor", "J. Smith"
    exif[40094] = "jetty".encode("utf-16-le")
    Image.new("RGB", (32, 24)).save(art_root / picture, exif=exif)
    write_sidecar(art_root, picture, {"language": "nl", "description": "Schepen."})

    with client_factory() as client:
        assert titled(client, picture) == {"und": "Harbor"}
        assert described(client, picture) == {"nl": "Schepen."}
        assert called(client, "J. Smith") == {"und": "J. Smith"}
        assert called(client, "jetty") == {"und": "jetty"}


def test_a_title_that_a_sidecar_tells_is_more_than_the_name_of_the_file(
    art_root: Path, client_factory: ClientFactory
) -> None:
    picture = "Albums/De_haven.png"
    make_image(art_root / picture, (10, 20, 30))
    write_sidecar(art_root, picture, {"language": "nl", "title": "De haven"})

    with client_factory() as client:
        mark(client, "Albums", "art")
        assert titled(client, picture) == {"nl": "De haven"}
        assert detail(client, picture)["texts"]["title"]["missing"] is True


def test_a_name_that_artwall_knows_in_any_language_gives_that_tag(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """The language of the file only counts for a new one."""
    make_image(art_root / HARBOR, (10, 20, 30))
    write_sidecar(art_root, HARBOR, {"language": "nl", "tags": ["Landscape", "wad"]})

    with client_factory() as client:
        assert detail(client, HARBOR)["tags"] == ["landscape", "wad"]
        assert called(client, "landscape") == {"en": "landscape", "nl": "landschap"}
        assert called(client, "wad") == {"nl": "wad"}


def test_each_copy_tells_the_language_of_its_own_sidecar(
    art_root: Path, client_factory: ClientFactory
) -> None:
    make_image(art_root / HARBOR, (10, 20, 30))
    copy = "Albums/Port.png"
    (art_root / copy).write_bytes((art_root / HARBOR).read_bytes())
    write_sidecar(art_root, HARBOR, {"language": "nl", "title": "De haven"})
    write_sidecar(
        art_root, copy, {"language": "de", "title": "Der Hafen", "tags": ["Schiff"]}
    )

    with client_factory() as client:
        assert titled(client, HARBOR) == {"nl": "De haven"}
        assert called(client, "Schiff") == {"de": "Schiff"}
