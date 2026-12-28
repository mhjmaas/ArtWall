"""A file that Artwall named after a title which only the Curator made: its name proves
nothing, whatever becomes of the work and of the name. A title that is the file's own
still does."""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from support.client import rescan
from support.curator_runs import artwork_id
from support.edit_requests import detail, save
from support.fake_source import Museum
from support.naming import (
    DUTCH,
    ENGLISH,
    FARM,
    IN_ENGLISH,
    SIGNAC,
    SOURCE,
    UNNAMED,
    has,
    is_refused,
    matching,
    no_match,
    run,
    titles,
    translate,
    try_to_match,
)
from support.paintings import as_file, brushwork
from support.pictures_to_add import described, saved, sent
from support.scripted_model import Script

SEURAT = "Georges Seurat"

pytestmark = pytest.mark.usefixtures("source")


def add_after(
    client: TestClient, taken: str = FARM, content: bytes = b"", **details: Any
) -> str:
    """Add a picture with the title and the artist of another work, and return where its
    file is."""
    work = detail(client, taken)
    found = {"title": work["id"], "artist": work["id"]}
    waiting = sent(client, content or as_file(brushwork(20)))["id"]
    given = {"title": work["title"], "artist": work["artist"], "found": found}
    added = saved(client, waiting, "Seascapes", **{**given, **details})
    path: str = added["artwork"]["relative_path"]
    return path


def rename(client: TestClient, art_root: Path, path: str, to: str) -> str:
    """Give a file another name on the disk, and return where it is then."""
    folder = path.rpartition("/")[0]
    (art_root / path).rename(art_root / folder / to)
    rescan(client)
    return next(
        one["relative_path"]
        for one in client.get("/api/art", params={"limit": 100}).json()["items"]
        if unicodedata.normalize("NFC", one["filename"])
        == unicodedata.normalize("NFC", to)
    )


@pytest.mark.parametrize("artist", [SIGNAC, SEURAT])
@pytest.mark.parametrize(
    "name",
    [
        None,
        "{by} - Farm in the Snow copy.jpg",
        "{by} - Farm in the Snow (2).jpg",
        "{by} - FARM IN THE SNOW.jpg",
        "farm_in_the_snow.jpg",
        "Farm in the Snow, Arles.jpg",
        "Snow on the farm.jpg",
        "Snow farm with two children and an old dog.jpg",
    ],
)
def test_the_name_proves_nothing(
    client: TestClient,
    scripts: list[Script],
    museum: Museum,
    art_root: Path,
    name: str | None,
    artist: str,
) -> None:
    """Also after another artist, another title, or both, and another name."""
    translate(client, scripts)
    path = add_after(client)
    assert path == f"Seascapes/{SIGNAC} - {ENGLISH}.jpg"
    if artist != SIGNAC:
        save(client, {"artist": artist, "title": "Winter"}, path)
    if name:
        path = rename(client, art_root, path, name.format(by=SIGNAC))
    has(museum, ENGLISH, artist)

    assert is_refused(try_to_match(client, scripts, path))


@pytest.mark.parametrize("result", ["Copy of Farm in the Snow", "Farm in the Snow II"])
def test_nor_does_what_a_copy_or_a_number_is_called(
    client: TestClient,
    scripts: list[Script],
    museum: Museum,
    art_root: Path,
    result: str,
) -> None:
    translate(client, scripts)
    path = add_after(client)
    path = rename(client, art_root, path, "Farm in the Snow copy II.jpg")
    has(museum, result)

    assert is_refused(try_to_match(client, scripts, path))


def test_a_name_with_letters_written_in_another_way(
    client: TestClient, scripts: list[Script], museum: Museum, art_root: Path
) -> None:
    """A drive can write an accent as a character of its own."""
    title = "Ferme enneigée près de Nîmes"
    run(client, scripts, FARM, no_match(**{**IN_ENGLISH, "title": title}))
    path = add_after(client)
    save(client, {"artist": SEURAT}, path)
    apart = unicodedata.normalize("NFD", f"{SIGNAC} - {title} copy.jpg")
    path = rename(client, art_root, path, apart)
    has(museum, title, SEURAT)

    assert is_refused(try_to_match(client, scripts, path))


@pytest.mark.parametrize("artist", [SIGNAC, SEURAT])
def test_a_title_that_was_cut_off_for_the_name(
    client: TestClient, scripts: list[Script], museum: Museum, artist: str
) -> None:
    """A file has room for 255 bytes, which can end within a word: another work can be
    called what is left."""
    title = "Farm in the Snow " + "beside the long road over the hills " * 7
    run(client, scripts, FARM, no_match(**{**IN_ENGLISH, "title": title}))
    path = add_after(client)
    assert len(path.encode()) > 240
    save(client, {"artist": artist, "title": "Winter"}, path)
    left = path.rpartition("/")[2].removesuffix(".jpg").partition(" - ")[2]
    assert not title.strip().endswith(left)

    for result in (left, "Farm in the Snow"):
        has(museum, result, artist)
        assert is_refused(try_to_match(client, scripts, path))


@pytest.mark.parametrize("artist", [SIGNAC, SEURAT])
def test_a_missing_work_that_returns_under_such_a_name(
    client: TestClient,
    scripts: list[Script],
    museum: Museum,
    art_root: Path,
    artist: str,
) -> None:
    """The Curator may not know the name that it had before in another folder, so it
    gets the title that this one has."""
    translate(client, scripts)
    content = as_file(brushwork(20))
    before = art_root / "Downloads" / "Anna Vos - Winter.jpg"
    before.parent.mkdir()
    before.write_bytes(content)
    rescan(client)
    before.unlink()
    rescan(client)
    path = add_after(client, content=content)
    if artist != SIGNAC:
        save(client, {"artist": artist, "title": "Winter"}, path)
    has(museum, ENGLISH, artist)

    assert is_refused(try_to_match(client, scripts, path))


def test_a_portrait_of_the_artist_does_not_tell_who_made_it(
    client: TestClient, scripts: list[Script], museum: Museum, art_root: Path
) -> None:
    """The translation can have a name in it, which then stands in the file."""
    title = "Monet Painting on the Coast"
    run(client, scripts, FARM, no_match(**{**IN_ENGLISH, "title": title}))
    path = add_after(client)
    save(client, {"artist": "", "title": "Winter"}, path)
    path = rename(client, art_root, path, f"{title}.jpg")
    has(museum, title, "Claude Monet")

    assert is_refused(try_to_match(client, scripts, path))


@pytest.mark.parametrize("own", ["name", "picture", "user"])
def test_what_is_really_its_own_still_proves_a_match(
    client: TestClient,
    scripts: list[Script],
    museum: Museum,
    art_root: Path,
    own: str,
) -> None:
    """It can even share a word with the title of the Curator."""
    title = "Snow at Louveciennes"
    translate(client, scripts)
    content = described(title) if own == "picture" else b""
    path = add_after(client, content=content)
    if own == "name":
        path = rename(client, art_root, path, f"{SIGNAC} - {title}.jpg")
    if own == "user":
        # The very words that the Curator had, but now the user typed them.
        title = ENGLISH
        save(client, {"title": "Winter"}, path)
        save(client, {"title": title}, path)
    has(museum, title)

    script, result = run(client, scripts, path, matching(SOURCE, title_language="en"))

    assert not is_refused(script)
    assert result == "curated"


def test_a_file_that_kept_its_own_name(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    """Without an artist, Artwall gives a file no other name. What the user called it is
    what the Curator says too."""
    translate(client, scripts)
    farm = artwork_id(client, FARM.rpartition("/")[2])
    waiting = sent(client, as_file(brushwork(20)), f"{ENGLISH}.jpg")["id"]
    details = {"title": ENGLISH, "found": {"title": farm}}
    path = saved(client, waiting, "Seascapes", **details)["artwork"]["relative_path"]
    assert path == f"Seascapes/{ENGLISH}.jpg"
    has(museum, ENGLISH)

    assert not is_refused(try_to_match(client, scripts, path))


def test_the_original_in_the_name_proves_it(
    client: TestClient, scripts: list[Script], museum: Museum
) -> None:
    translate(client, scripts)
    save(client, {"title": "Untitled", "artist": SIGNAC}, UNNAMED)
    has(museum, DUTCH)

    assert not is_refused(try_to_match(client, scripts))
    assert titles(client, UNNAMED)["en"] == ("Untitled", "user")
