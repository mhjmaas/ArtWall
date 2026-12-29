"""The image as Docker and Home Assistant run it. Only with ARTWALL_IMAGE, which names
a built image: `docker build -t artwall:try .` and then
`ARTWALL_IMAGE=artwall:try uv run --project e2e pytest e2e/image`."""

from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest
import yaml

from artwall.thumbnails.store import OWN_FOLDER
from support.files import file_snapshot, make_image

IMAGE = os.environ.get("ARTWALL_IMAGE", "")
pytestmark = pytest.mark.skipif(not IMAGE, reason="ARTWALL_IMAGE names no image")

CONFIG = Path(__file__).parents[2] / "home_assistant" / "config.yaml"
STOP_SECONDS = 10
"""What Docker and Home Assistant give before they kill it."""


def docker(*arguments: str) -> str:
    done = subprocess.run(
        ["docker", *arguments], capture_output=True, text=True, timeout=60, check=False
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def log_of(name: str) -> str:
    return subprocess.run(
        ["docker", "logs", name],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=60,
        check=False,
    ).stdout


@contextmanager
def container(*options: str) -> Iterator[str]:
    """Run the image in the background, and return the container's name."""
    name = f"artwall-test-{uuid.uuid4().hex[:8]}"
    docker("run", "--detach", "--init", "--name", name, *options, IMAGE)
    try:
        yield name
    except BaseException:
        print(log_of(name))
        raise
    finally:
        docker("rm", "--force", "--volumes", name)


def folder(source: Path, target: str, *more: str) -> str:
    return ",".join([f"--mount=type=bind,source={source},target={target}", *more])


def wait_until_healthy(name: str) -> None:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        state = docker("inspect", "--format", "{{json .State}}", name)
        told: dict[str, Any] = json.loads(state)
        if told["Health"]["Status"] == "healthy":
            return
        assert told["Running"], log_of(name)
        time.sleep(0.2)
    pytest.fail(f"Never healthy: {log_of(name)}")


def base_url(name: str, port: int = 8080) -> str:
    """Return where Docker published the port."""
    return "http://" + docker("port", name, f"{port}/tcp").splitlines()[0]


def answer(url: str, **headers: str) -> tuple[int, Any]:
    try:
        with urlopen(Request(url, headers=headers), timeout=10) as response:
            body = response.read()
            status = response.status
    except HTTPError as error:
        return error.code, error.read().decode()
    try:
        return status, json.loads(body)
    except ValueError:
        return status, body


def wall_of(url: str, count: int) -> list[dict[str, Any]]:
    """Wait until this many works hang on the wall."""
    deadline = time.monotonic() + 30
    items: list[dict[str, Any]] = []
    while time.monotonic() < deadline:
        _, told = answer(f"{url}/api/art")
        items = told["items"]
        if len(items) == count:
            return items
        time.sleep(0.2)
    pytest.fail(f"{len(items)} works on the wall, and not {count}")


@pytest.fixture
def art(tmp_path: Path) -> Path:
    make_image(tmp_path / "art" / "Sea.png", (10, 90, 200))
    make_image(tmp_path / "art" / "Odd #1" / "Étude 50%20?.png", (90, 10, 20))
    return tmp_path / "art"


@pytest.fixture
def data(tmp_path: Path) -> Path:
    (tmp_path / "data").mkdir()
    return tmp_path / "data"


PUBLISHED = ("--publish", "127.0.0.1::8080")
MYSELF = ("--user", f"{os.getuid()}:{os.getgid()}")


def test_it_serves_the_wall_and_keeps_its_data_and_stops_in_time(
    art: Path, data: Path
) -> None:
    before = file_snapshot(art)
    folders = (folder(art, "/art"), folder(data, "/data"))
    with container(*PUBLISHED, *MYSELF, *folders) as name:
        wait_until_healthy(name)
        url = base_url(name)
        works = wall_of(url, 2)
        status, picture = answer(url + works[0]["thumbnail_url"])
        assert (status, picture[:4]) == (200, b"RIFF")
        status, page = answer(f"{url}/")
        assert status == 200
        assert b'id="root"' in page
        started = time.monotonic()
        docker("stop", "--time", str(STOP_SECONDS), name)
        assert time.monotonic() - started < STOP_SECONDS / 2
        assert docker("inspect", "--format", "{{.State.ExitCode}}", name) in (
            "0",
            "143",
        )
        docker("start", name)
        wait_until_healthy(name)
        assert {one["id"] for one in wall_of(base_url(name), 2)} == {
            one["id"] for one in works
        }
    assert file_snapshot(art) == before
    for path in [*data.rglob("*"), art / OWN_FOLDER]:
        assert path.stat().st_uid == os.getuid()


def test_it_stops_in_time_while_a_page_is_open(art: Path, data: Path) -> None:
    with container(*PUBLISHED, folder(art, "/art"), folder(data, "/data")) as name:
        wait_until_healthy(name)
        with urlopen(f"{base_url(name)}/api/scan/events", timeout=10) as live:
            live.readline()
            started = time.monotonic()
            docker("stop", "--time", str(STOP_SECONDS), name)
            assert time.monotonic() - started < STOP_SECONDS / 2


def test_read_only_art_is_shown_and_left_alone(art: Path, data: Path) -> None:
    mounts = (folder(art, "/art", "readonly"), folder(data, "/data"))
    with container(*PUBLISHED, *MYSELF, *mounts) as name:
        wait_until_healthy(name)
        url = base_url(name)
        for work in wall_of(url, 2):
            assert answer(url + work["thumbnail_url"])[0] == 200
    assert not (art / OWN_FOLDER).exists()


def test_a_missing_art_folder_is_no_empty_library(data: Path) -> None:
    with container(*PUBLISHED, folder(data, "/data")) as name:
        wait_until_healthy(name)
        deadline = time.monotonic() + 20
        told: dict[str, Any] = {}
        while time.monotonic() < deadline and not told.get("error"):
            _, told = answer(f"{base_url(name)}/api/scan/status")
            time.sleep(0.2)
        assert told["error"] == {
            "code": "art-folder-missing",
            "values": {"folder": "/art"},
        }


def test_nothing_of_the_checkout_is_in_it() -> None:
    script = (
        "find / -xdev ( -name .env* -o -name *.sqlite3 -o -name node_modules"
        " -o -name tests -path */artwall/* -o -name .git ) -not -path /proc/*"
    )
    found = docker("run", "--rm", IMAGE, *script.split())
    assert found == ""


def test_in_home_assistant_only_the_gateway_gets_in(art: Path, data: Path) -> None:
    """With the environment that the app's config.yaml gives, and its options."""
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    options = config["options"] | {"art_folder": "/media/art", "direct_port": False}
    (data / "options.json").write_text(json.dumps(options))
    given = [f"--env={name}={value}" for name, value in config["environment"].items()]
    media = art.parent / "media"
    media.mkdir()
    art.rename(media / "art")
    mounts = (folder(media, "/media"), folder(data, "/data"))
    ports = ("--publish", "127.0.0.1::8080", "--publish", "127.0.0.1::8098")

    with container(*ports, *given, *mounts) as name:
        # Its own check asks from inside, and may.
        wait_until_healthy(name)
        status, words = answer(f"{base_url(name)}/api/art")
        assert (status, words) == (403, "Open Artwall in Home Assistant.")
        with pytest.raises((URLError, ConnectionError)):
            answer(f"{base_url(name, 8098)}/api/health")

    (data / "options.json").write_text(json.dumps(options | {"direct_port": True}))
    with container(*ports, *given, *mounts) as name:
        wait_until_healthy(name)
        assert answer(f"{base_url(name)}/api/art")[0] == 403
        wall_of(base_url(name, 8098), 2)
