"""What the names of identical files tell, which are one artwork."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from support.client import ClientFactory, rescan
from support.copies import copy_to
from support.file_name_requests import file_names, hang_paintings, switch
from support.files import make_image

SCAN = "By Artist/IMG_1.png"
KISS = "By Century/Gustav Klimt - The Kiss.png"
KISS_DATED = "By Movement/Klimt, Gustav - Der Kuss (1908).png"


def told(client: TestClient) -> tuple[str, str | None, int | None]:
    """Return the title, artist, and year of the picture with copies."""
    page = client.get("/api/art", params={"folder": "By Artist", "limit": 100}).json()
    [work] = page["items"]
    return work["title"], work["artist"], work["year"]


def hang_the_kiss(art_root: Path) -> None:
    make_image(art_root / SCAN, (240, 200, 10))
    copy_to(art_root, SCAN, KISS, KISS_DATED)


def test_the_first_file_whose_name_tells_it_gives_the_details(
    art_root: Path, client_factory: ClientFactory
) -> None:
    """Not only the one where it hangs, and the year can be in the name of another."""
    hang_paintings(art_root)
    hang_the_kiss(art_root)
    with client_factory() as client:
        assert file_names(client)["read"] is True
        assert told(client) == ("The Kiss", "Gustav Klimt", 1908)


def test_switching_on_reads_the_names_of_every_copy(
    client: TestClient, art_root: Path
) -> None:
    """And each work counts once, with the first of its files that tells anything."""
    hang_the_kiss(art_root)
    rescan(client)
    assert told(client) == ("IMG 1", None, None)
    before = file_names(client)
    assert (before["pictures"], before["named"]) == (4, 1)
    assert before["example"] == "Gustav Klimt - The Kiss.png"

    switch(client, True)

    assert told(client) == ("The Kiss", "Gustav Klimt", 1908)


def test_the_name_of_a_missing_copy_tells_nothing(
    client: TestClient, art_root: Path
) -> None:
    hang_the_kiss(art_root)
    rescan(client)
    (art_root / KISS).unlink()
    rescan(client)

    switch(client, True)

    assert told(client) == ("Der Kuss", "Gustav Klimt", 1908)


def test_a_title_that_is_the_name_of_any_file_is_replaced(
    client: TestClient, art_root: Path
) -> None:
    """Also when that file is elsewhere since, unless the user filled one in."""
    make_image(art_root / SCAN, (240, 200, 10))
    page = rescan(client)
    work = next(one for one in page["items"] if one["relative_path"] == SCAN)
    (art_root / SCAN).rename(art_root / "By Artist" / "IMG_2.png")
    rescan(client)
    copy_to(art_root, "By Artist/IMG_2.png", KISS)
    rescan(client)
    assert told(client) == ("IMG 1", None, None)

    switch(client, True)
    assert told(client) == ("The Kiss", "Gustav Klimt", None)

    client.patch(f"/api/art/{work['id']}", json={"title": "Mine"})
    switch(client, True)
    assert told(client)[0] == "Mine"
