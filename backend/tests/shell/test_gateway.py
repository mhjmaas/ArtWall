"""Behind Home Assistant: who may reach Artwall's port, and under which prefix."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings

GATEWAY = "172.30.32.2"
PREFIX = "/api/hassio_ingress/Ab3_x-9"
THROUGH = {"X-Ingress-Path": PREFIX}


@contextmanager
def asked_by(
    address: str, settings: Settings, port: int = 8080
) -> Iterator[TestClient]:
    """Run Artwall as an app of Home Assistant, asked by this address."""
    app = create_app(replace(settings, gateway=GATEWAY, direct_port=8098))
    base_url = f"http://artwall:{port}"
    with TestClient(app, base_url=base_url, client=(address, 50_000)) as client:
        yield client


def test_the_gateway_gets_pages_under_its_prefix(settings: Settings) -> None:
    with asked_by(GATEWAY, settings) as client:
        for path in ("/", "/setup/model", "/artwork/~YWJj", "/add"):
            page = client.get(path, headers=THROUGH).text
            assert f'name="artwall-prefix" content="{PREFIX}"' in page
            assert f'src="{PREFIX}/static/assets/' in page
            assert f'href="{PREFIX}/static/assets/' in page
            assert f'href="{PREFIX}/static/icon.svg"' in page
            assert '"./' not in page
        assert client.get("/api/art", headers=THROUGH).status_code == 200


def test_built_files_do_not_say_where_they_are(settings: Settings) -> None:
    """A stylesheet finds its fonts and pictures wherever it is served."""
    with asked_by(GATEWAY, settings) as client:
        page = client.get("/", headers=THROUGH).text
        for file in page.split(f"{PREFIX}/static/")[1:]:
            built = client.get(f"/static/{file.split(chr(34))[0]}")
            assert built.status_code == 200
            assert "/static/" not in built.text


@pytest.mark.parametrize("address", ["172.30.33.4", "172.30.32.1", "127.0.0.1"])
def test_nobody_else_gets_past_the_login(settings: Settings, address: str) -> None:
    """Such as another app of Home Assistant, which knows the header too."""
    with asked_by(address, settings) as client:
        for path in ("/", "/api/art", "/api/rescan", "/static/ysabeau-OFL.txt"):
            headers = {**THROUGH, "X-Forwarded-For": GATEWAY}
            refused = client.get(path, headers=headers)
            assert refused.status_code == 403
            assert "Home Assistant" in refused.text
        assert client.post("/api/rescan").status_code == 403


def test_the_container_can_ask_about_its_own_health(settings: Settings) -> None:
    with asked_by("127.0.0.1", settings) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
    with asked_by("172.30.33.4", settings) as client:
        assert client.get("/api/health").status_code == 403


@pytest.mark.parametrize(
    "prefix",
    [
        "//evil.example",
        "https://evil.example",
        '/api/hassio_ingress/a"><script>',
        "/api/hassio_ingress/a/../b",
        "/api/hassio_ingress/",
        "/other/abc",
    ],
)
def test_a_prefix_of_another_form_is_refused(settings: Settings, prefix: str) -> None:
    with asked_by(GATEWAY, settings) as client:
        assert client.get("/", headers={"X-Ingress-Path": prefix}).status_code == 400


def test_the_direct_port_has_no_prefix_and_no_gateway(settings: Settings) -> None:
    with asked_by("192.168.1.20", settings, port=8098) as client:
        page = client.get("/", headers=THROUGH)
        assert page.status_code == 200
        assert 'name="artwall-prefix" content=""' in page.text


def test_standalone_never_believes_the_header(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        page = client.get("/", headers=THROUGH).text
        assert 'name="artwall-prefix" content=""' in page
        assert 'src="/static/assets/' in page
