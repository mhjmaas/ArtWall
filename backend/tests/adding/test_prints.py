"""The prints of the user's works, which follow what hangs."""

from __future__ import annotations

import sqlite3
from hashlib import sha256
from pathlib import Path

import pytest
from PIL import Image

from artwall.adding import waiting
from artwall.adding.alike import making
from artwall.core.config import Settings
from artwall.lookup.by_artist.likeness import is_print, print_of
from artwall.lookup.results.picture import UnusablePictureError
from support.alike import hang, prints, prints_file, titles_like, wait_for_prints
from support.client import ClientFactory, rescan
from support.files import cache_files, make_huge_picture
from support.paintings import as_file, brushwork
from support.pictures_to_add import lose, saved, sent

pytestmark = pytest.mark.usefixtures("prints_at_once")

FIRST = 3
"""The works of the art root."""


def test_they_follow_scans_and_added_works(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    with client_factory() as client:
        first = wait_for_prints(settings, FIRST)
        assert all(map(is_print, first.values()))
        content = as_file(brushwork(1))
        (art_root / "New.jpg").write_bytes(content)
        rescan(client)
        wait_for_prints(settings, FIRST + 1)
        saved(client, sent(client, as_file(brushwork(2)))["id"])
        wait_for_prints(settings, FIRST + 2)
        # Other content is another picture.
        other = as_file(brushwork(3))
        (art_root / "New.jpg").write_bytes(other)
        rescan(client)
        found = wait_for_prints(
            settings, lambda now: sha256(other).hexdigest() in now and len(now) == 5
        )
        assert sha256(content).hexdigest() not in found


def test_that_of_a_missing_work_stays_until_the_work_is_removed(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    """Its drive may be back soon, and reading all of that again can take hours."""
    with client_factory() as client:
        wait_for_prints(settings, FIRST)
        lose(client, art_root, "Albums/Dawn.jpg")
        hang(art_root, "New.jpg", brushwork(1))
        rescan(client)
        wait_for_prints(settings, FIRST + 1)
        told = {"works": 1, "copies": 0}
        assert client.delete("/api/scan/missing", params=told).is_success
        wait_for_prints(settings, FIRST)


def test_they_stay_after_a_restart_and_after_starting_over(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    with client_factory():
        before = wait_for_prints(settings, FIRST)

    def never(*_: object) -> None:
        raise AssertionError("It is there already")

    monkeypatch.setattr(making, "_print_of", never)
    with client_factory() as client:
        assert client.post("/api/start-over", json={"settings_too": False}).is_success
        rescan(client)
        assert prints(settings) == before


def test_it_goes_on_where_it_stopped(
    client_factory: ClientFactory, settings: Settings
) -> None:
    with client_factory():
        wait_for_prints(settings, FIRST)
    with sqlite3.connect(prints_file(settings)) as connection:
        connection.execute("DELETE FROM prints WHERE rowid = 2")
    with client_factory():
        wait_for_prints(settings, FIRST)


@pytest.mark.parametrize(
    "problem",
    ["damaged", "cut off", "another version", "half made", "without its table"],
)
def test_a_file_that_is_not_right_is_made_anew(
    client_factory: ClientFactory, settings: Settings, art_root: Path, problem: str
) -> None:
    hang(art_root, "New.jpg", brushwork(1))
    path = prints_file(settings)
    with client_factory():
        before = wait_for_prints(settings, FIRST + 1)
    if problem == "damaged":
        path.write_bytes(b"no database" * 1000)
    elif problem == "cut off":
        path.write_bytes(path.read_bytes()[:5000])
    elif problem == "half made":
        with sqlite3.connect(path) as connection:
            connection.execute("PRAGMA user_version = 0")
    elif problem == "without its table":
        with sqlite3.connect(path) as connection:
            connection.execute("DROP TABLE prints")
    else:
        with sqlite3.connect(path) as connection:
            connection.execute("DROP TABLE prints")
            connection.execute("CREATE TABLE prints (other TEXT)")
            connection.execute("PRAGMA user_version = 99")
    with client_factory() as client:
        assert wait_for_prints(settings, FIRST + 1) == before
        assert titles_like(client, brushwork(1), quality=60) == ["New"]


def test_a_file_that_is_damaged_meanwhile_is_filled_again(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    with client_factory() as client:
        wait_for_prints(settings, FIRST)
        prints_file(settings).write_bytes(b"no database" * 1000)
        assert titles_like(client, brushwork(1)) == []
        wait_for_prints(settings, FIRST)


@pytest.mark.parametrize("name", ["Work.tif", "Work.bmp", "Work.gif", "Work.webp"])
def test_every_format_that_hangs_gets_one(
    client_factory: ClientFactory, settings: Settings, art_root: Path, name: str
) -> None:
    hang(art_root, name, brushwork(1))
    with client_factory() as client:
        wait_for_prints(settings, FIRST + 1)
        assert titles_like(client, brushwork(1), quality=80) == ["Work"]


def test_a_very_large_picture_gets_one_but_not_from_a_source(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    large = brushwork(1).convert("L").resize((11_548, 8_661), Image.Resampling.NEAREST)
    assert large.width * large.height > 100_000_000
    content = hang(art_root, "Large.png", large, compress_level=1)
    with client_factory():
        found = wait_for_prints(settings, FIRST + 1)
        assert all(map(is_print, found.values()))
    with pytest.raises(UnusablePictureError):
        print_of(content)


def test_a_picture_that_cannot_be_read_is_tried_once_and_stops_nothing(
    client_factory: ClientFactory,
    settings: Settings,
    art_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_huge_picture(art_root / "Huge.png")
    (art_root / "Broken.jpg").write_bytes(as_file(brushwork(1))[:5000] + b"\xff\xd9")
    tried = []
    original = making.PrintMaker._of_original

    def of_original(maker: making.PrintMaker, sha256: str) -> bytes | None:
        tried.append(sha256)
        return original(maker, sha256)

    monkeypatch.setattr(making.PrintMaker, "_of_original", of_original)
    with client_factory() as client:
        found = wait_for_prints(settings, FIRST + 2)
        assert list(map(is_print, found.values())).count(False) >= 1
        hang(art_root, "New.jpg", brushwork(2))
        rescan(client)
        wait_for_prints(settings, FIRST + 3)
        assert titles_like(client, brushwork(2), quality=60) == ["New"]
    assert len(tried) == len(set(tried)) == FIRST + 3


def test_a_file_that_is_gone_for_a_while_is_tried_again(
    client_factory: ClientFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nothing is known of its picture then."""
    failing = [True]
    original = making._print_of

    def print_of_one(file):  # type: ignore[no-untyped-def]
        if failing and "Dawn" in str(file.name):
            failing.clear()
            raise OSError(5, "Input/output error")
        return original(file)

    monkeypatch.setattr(making, "_print_of", print_of_one)
    with client_factory() as client:
        wait_for_prints(settings, FIRST - 1)
        rescan(client)
        wait_for_prints(settings, FIRST)


def test_a_stored_thumbnail_spares_the_original_and_none_is_stored(
    client_factory: ClientFactory,
    settings: Settings,
    art_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hang(art_root, "New.jpg", brushwork(1))
    with client_factory():
        wait_for_prints(settings, FIRST + 1)
        assert cache_files(settings) == []
    monkeypatch.setattr(making, "WAIT_SECONDS", 3600)
    with client_factory() as client:
        for item in client.get("/api/art").json()["items"]:
            assert client.get(item["thumbnail_url"]).status_code == 200
    prints_file(settings).unlink()
    monkeypatch.setattr(making, "WAIT_SECONDS", 0)
    monkeypatch.setattr(making.PrintMaker, "_of_original", lambda *_: None)
    with client_factory():
        wait_for_prints(settings, FIRST + 1)


def test_none_are_made_while_nothing_can_be_added(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    art_root.chmod(0o555)
    try:
        with client_factory() as client:
            assert client.get("/api/pictures-to-add/art-folder").json()["read_only"]
            rescan(client)
            assert titles_like(client, brushwork(1)) == []
            assert prints(settings) == {}
    finally:
        art_root.chmod(0o755)
    with client_factory():
        wait_for_prints(settings, FIRST)


def test_none_are_made_when_the_disk_is_almost_full(
    client_factory: ClientFactory, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    room = [1000]
    monkeypatch.setattr(making, "free_bytes", lambda _: room[0])
    with client_factory() as client:
        rescan(client)
        assert prints(settings) == {}
        room[0] = waiting.MIN_FREE_BYTES
        rescan(client)
        wait_for_prints(settings, FIRST)
