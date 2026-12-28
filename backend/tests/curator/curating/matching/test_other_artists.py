"""A match under another artist's name than the file's: only the pictures can tell that
it is the same work, because it can be a copy, or one with the same title."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.curator.model.store import ModelStore
from support.client import rescan
from support.curating import (
    LA_ROCHELLE,
    LA_ROCHELLE_PICTURE,
    curated,
    details,
    edit,
    looking_at,
    saving,
    searching,
)
from support.curator_runs import artwork_id, seeing
from support.fake_source import Answer, Museum
from support.file_name_requests import switch
from support.files import make_image
from support.names_in_languages import ATTRIBUTED, BY_ANOTHER, NOBODY
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script

SEARCH = searching("La Rochelle")
OTHER_ARTIST = "This result is by another artist than the file's"


@pytest.fixture
def art_root(art_root: Path) -> Path:
    """The art root, with a picture that can be recognized."""
    path = art_root / "By Artist" / "Signac" / "Paul Signac - La Rochelle.jpg"
    brushwork(1).save(path)
    for name in ("Paul Signac - Sunset at Sea", "Sunset at Sea - Paul Signac"):
        make_image(path.with_name(f"{name}.jpg"), (len(name), ord(name[0]), 9))
    return art_root


@pytest.fixture
def harbour(client: TestClient) -> str:
    """The ID of a work whose file does not tell the artist."""
    return artwork_id(client, "Die Welle.jpg")


def found_by(museum: Museum, artist: str | None, **more: Any) -> None:
    """Have the museum find La Rochelle under this name."""
    museum.answers["/search"] = {
        "data": [{**LA_ROCHELLE, "artist_title": artist, **more}]
    }


def matching() -> Script:
    return Script([SEARCH, saving(verdict="the same work", result=0)])


def is_refused(client: TestClient, scripts: list[Script], artwork: str) -> bool:
    script = matching()
    scripts.append(script)
    curated(client, artwork)
    problem = script.answers[1].get("problem", "")
    assert not problem or problem.startswith(OTHER_ARTIST)
    return bool(problem)


@pytest.mark.parametrize(
    ("own", "artist"),
    [
        ("Paul Signac", "Paul Signac"),
        ("Paul Signac", "SIGNAC, Paul"),
        ("Signac, Paul", "Paul Signac"),
        ("Signac", "Paul Signac"),
        ("P. Signac", "Paul Signac"),
        ("Paul Signac", "Paul Signac (French, 1863–1935)"),
        ("Paul Signac", "Attributed to Paul Signac"),
        ("Paul Signac", None),
        ("Paul Cézanne", "Paul Cezanne"),
        ("Wassily Kandinsky", "Vasily Kandinsky"),
        ("Rembrandt", "Rembrandt van Rijn"),
        ("Rembrandt van Rijn", "Rembrandt"),
        ("Edgar Degas", "Hilaire Germain Edgar Degas"),
        ("Henri-Edmond Cross", "Henri-Edmond Cross (Henri-Edmond Delacroix)"),
        ("Joaquín Sorolla", "Joaquín Sorolla y Bastida"),
        ("Vincent van Gogh", "Gogh, Vincent van"),
        ("After Rembrandt", "After Rembrandt van Rijn"),
        ("Unknown artist", "Paul Signac"),
        ("Unidentified", "Paul Signac"),
        ("JMW Turner", "Joseph Mallord William Turner"),
        ("Joseph Mallord William Turner", "J.M.W. Turner"),
        ("Maurits Cornelis Escher", "MC Escher"),
        ("LS Lowry", "Laurence Stephen Lowry"),
        ("L. S. Lowry", "LS Lowry"),
        ("LS Lowry", "L.S. Lowry"),
        ("LS Lowry", "Lowry, L. S."),
        ("A. J. Casson", "AJ Casson"),
        ("Joaquín Sorolla", "Sorolla y Bastida, Joaquín"),
        ("NC Wyeth", "Wyeth, Newell Convers"),
        ("Hiroshige", "Hiroshige I"),
        ("Pieter Bruegel de Oude", "Pieter Bruegel l'Ancien"),
        ("Pieter Bruegel de Oude", "Pieter Bruegel the Elder"),
        *((name, "Rembrandt van Rijn") for name in ATTRIBUTED.values()),
        *((names[0], "Paul Signac") for names in NOBODY.values()),
    ],
)
def test_other_spellings_of_the_same_artist_need_no_look(
    client: TestClient,
    scripts: list[Script],
    harbour: str,
    museum: Museum,
    own: str,
    artist: str | None,
) -> None:
    edit(client, harbour, {"title": "La Rochelle", "artist": own})
    found_by(museum, artist)

    assert not is_refused(client, scripts, harbour)


@pytest.mark.parametrize(
    ("own", "artist"),
    [
        ("John James Audubon", "Robert Havell"),
        ("Camille Pissarro", "Lucien Pissarro"),
        ("Jean-Baptiste Greuze", "Jean-Baptiste Camille Corot"),
        ("Paul Signac", "Paul Cézanne"),
        ("Pieter Bruegel the Elder", "Pieter Bruegel the Younger"),
        ("Paul Signac", "After Paul Signac"),
        ("Rembrandt", "Workshop of Rembrandt"),
        ("Paul Signac", "Unknown artist"),
        ("Paul Signac", "Unidentified artist"),
        ("NC Wyeth", "Andrew Wyeth"),
        ("L. Pissarro", "Camille Pissarro"),
        ("Hiroshige", "Hiroshige II"),
        ("Pieter Bruegel de Jonge", "Pieter Bruegel the Elder"),
        ("Jan de Jonge", "Jan Steen"),
        *(("Rembrandt", name) for names in BY_ANOTHER.values() for name in names),
        *(("Paul Signac", names[0]) for names in NOBODY.values()),
    ],
)
def test_the_same_title_by_another_artist_is_refused_without_a_look(
    client: TestClient,
    scripts: list[Script],
    harbour: str,
    museum: Museum,
    own: str,
    artist: str,
) -> None:
    edit(client, harbour, {"title": "La Rochelle", "artist": own})
    found_by(museum, artist)

    assert is_refused(client, scripts, harbour)
    assert details(client, harbour)["curators_notes"] is None


@pytest.mark.parametrize(
    ("file", "artist", "refused"),
    [
        ("{} - Sunset at Sea", "Paul Signac", False),
        ("{} - Sunset at Sea", "John Singer Sargent", True),
        ("Sunset at Sea - {}", "Paul Signac", False),
        # The title stands where the artist is expected, so nothing tells the artist.
        ("Sunset at Sea - {}", "John Singer Sargent", False),
    ],
)
def test_the_artist_in_the_name_of_the_file_counts_as_well(
    client: TestClient,
    scripts: list[Script],
    museum: Museum,
    file: str,
    artist: str,
    refused: bool,
) -> None:
    sunset = artwork_id(client, f"{file.format('Paul Signac')}.jpg")
    assert details(client, sunset)["artist"] is None
    found_by(museum, artist, title="Sunset at Sea")

    assert is_refused(client, scripts, sunset) is refused


@pytest.mark.parametrize("reading", [False, True], ids=["not read", "read"])
def test_a_title_in_the_place_of_the_artist_is_no_other_artist(
    client: TestClient,
    scripts: list[Script],
    museum: Museum,
    art_root: Path,
    reading: bool,
) -> None:
    make_image(art_root / "Seascapes" / "Winter Landscape - morning.jpg", (7, 77, 7))
    rescan(client)
    switch(client, reading)
    landscape = artwork_id(client, "Winter Landscape - morning.jpg")
    known = details(client, landscape)["artist"]
    assert known == ("Winter Landscape" if reading else None)
    found_by(museum, "Alfred Sisley", title="Winter Landscape", image_id=None)

    assert not is_refused(client, scripts, landscape)
    assert details(client, landscape)["artist"] == "Alfred Sisley"


def test_a_relative_of_the_artist_in_the_name_of_the_file_is_another_artist(
    client: TestClient, scripts: list[Script], museum: Museum, art_root: Path
) -> None:
    file = "Camille Pissarro - Sunset at Sea.jpg"
    make_image(art_root / "Seascapes" / file, (7, 77, 7))
    rescan(client)
    found_by(museum, "Lucien Pissarro", title="Sunset at Sea")

    assert is_refused(client, scripts, artwork_id(client, file))


def test_a_work_without_a_known_artist_needs_no_look(
    client: TestClient, scripts: list[Script], harbour: str, museum: Museum
) -> None:
    found_by(museum, "Karl Hagemeister", title="Die Welle")

    assert not is_refused(client, scripts, harbour)
    assert details(client, harbour)["artist"] == "Karl Hagemeister"


def test_a_model_that_looked_at_both_pictures_can_save_it(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    seeing(ModelStore(client.app.state.settings.data_dir))  # type: ignore[attr-defined]
    edit(client, signac, {"title": "La Rochelle", "artist": "Paul Signac"})
    museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(2)))
    found_by(museum, "Robert Havell")
    match = saving(verdict="the same work", result=0)
    script = Script([SEARCH, match, looking_at(signac), match])
    scripts.append(script)

    curated(client, signac)

    assert "Look at both pictures first" in script.answers[1]["problem"]
    assert details(client, signac)["curation_status"] == "curated"


def test_a_picture_that_artwall_recognized_is_enough(
    client: TestClient, scripts: list[Script], signac: str, museum: Museum
) -> None:
    """Also for a model that sees no pictures."""
    edit(client, signac, {"title": "La Rochelle", "artist": "Paul Signac"})
    found_by(museum, "Robert Havell")
    match = saving(verdict="the same work", result=0)

    def comparing(_: Script) -> Calls:
        """Search again, once the museum has the picture."""
        museum.answers[LA_ROCHELLE_PICTURE] = Answer(as_file(brushwork(1)))
        return [("search_sources", {"words": "La Rochelle", "like": signac})]

    script = Script([SEARCH, match, comparing, match])
    scripts.append(script)

    curated(client, signac)

    assert "You do not see pictures" in script.answers[1]["problem"]
    assert "saved" in script.answers[-1]
    assert details(client, signac)["curation_status"] == "curated"


def test_without_a_picture_it_hears_that_it_is_no_clear_match(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    seeing(ModelStore(client.app.state.settings.data_dir))  # type: ignore[attr-defined]
    sunset = artwork_id(client, "Paul Signac - Sunset at Sea.jpg")
    found_by(museum, "Robert Havell", title="Sunset at Sea", image_id=None)
    script = Script(
        [
            SEARCH,
            saving(verdict="the same work", result=0),
            saving(considered=[(0, "Nothing to compare it with")]),
        ]
    )
    scripts.append(script)

    curated(client, sunset)

    problem = script.answers[1]["problem"]
    assert "It has no picture to compare" in problem
    assert "look_at_picture" not in problem
    work = details(client, sunset)
    assert work["curation_status"] == "unable-to-match"
    assert [one["title"] for one in work["curator_candidates"]] == ["Sunset at Sea"]
