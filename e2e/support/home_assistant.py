"""A stand-in for Home Assistant around Artwall: its gateway, and the page with the
sidebar that shows an app in a frame.

It does what Home Assistant did on 2026-12-21, as far as an app notices:

- Core and the Supervisor each decode the path of an address, and write a new one for
  the next. Core quotes it again, and the Supervisor does not
  (`homeassistant/components/hassio/ingress.py`, `supervisor/api/ingress.py`).
- Both refuse addresses that look like an attack
  (`homeassistant/components/http/security_filter.py`).
- The Supervisor reads a request whole and refuses more than 16 MiB, except for a `POST`
  to an app with `ingress_stream`. That one it passes on as a stream, in chunks, as Core
  does with every request (`supervisor/api/ingress.py`).
- Both answer with status 502 while the app does not (the same files).
- The page tells the frame its address, and changes it when the frame asks
  (`src/panels/app/ha-panel-app.ts` of the frontend).
- The page is `100vh` high, and so is the frame in it (`src/html/index.html.template`).
- It keeps the frame clear of the edges of the screen, unless the frame says that it does
  so itself. A header is above the frame where the sidebar has no room
  (`src/panels/app/ha-panel-app.ts`).
- The page has a `<home-assistant>` element, whose `hass.config.language` is the language
  of Home Assistant itself. The `lang` of the page is that of the person who looks (tried
  with 2026.12.3).
"""

from __future__ import annotations

import asyncio
import re
import threading
from collections.abc import Awaitable, Callable, Coroutine, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar
from urllib.parse import quote, unquote

import yaml
from aiohttp import ClientError, ClientSession, ClientTimeout, StreamReader, web
from yarl import URL

from support.server import NOWHERE, Server, restartable_server

T = TypeVar("T")

TOKEN = "Tk3-n_x9"
PREFIX = f"/api/hassio_ingress/{TOKEN}"
PANEL = "/1a2b3c4d_artwall"

_CONFIG = Path(__file__).parents[2] / "home_assistant" / "config.yaml"
_MOST_AT_ONCE = 16 * 1024 * 1024

_ATTACKS = re.compile(
    r"proc/self/environ|<.*script.*>|(\.\.//?)+|[a-zA-Z0-9_]=/([a-z0-9_.]//?)+"
    r"|union.*select.*\(|union.*all.*select|concat.*\(",
    re.IGNORECASE,
)
_KEPT_FROM_ANSWER = {
    "transfer-encoding",
    "content-length",
    "content-type",
    "content-encoding",
}

_PAGE = """<!doctype html>
<html lang="PERSON">
<meta name="viewport" content="width=device-width, viewport-fit=cover">
<title>Home Assistant</title>
<style>
  html {
    height: 100vh; background: #111; color: #e1e1e1;
    --top: var(--app-safe-area-inset-top, env(safe-area-inset-top, 0px));
    --right: var(--app-safe-area-inset-right, env(safe-area-inset-right, 0px));
    --bottom: var(--app-safe-area-inset-bottom, env(safe-area-inset-bottom, 0px));
    --left: var(--app-safe-area-inset-left, env(safe-area-inset-left, 0px));
  }
  body { margin: 0; display: flex; height: 100%; }
  nav { box-sizing: border-box; width: calc(200px + var(--left)); padding: var(--top) 0 0 var(--left); }
  main { flex: 1; min-width: 0; --beside: 0px; }
  header { display: none; }
  iframe {
    display: block; box-sizing: border-box; width: 100%; height: 100%; border: 0;
    background: #111; padding: var(--top) var(--right) var(--bottom) var(--beside);
  }
  iframe.handle-safe-area { padding: 0; }
  @media (width <= 870px) {
    nav { width: 0; padding: 0; overflow: hidden; }
    main { --beside: var(--left); }
    header {
      display: block; box-sizing: border-box; height: calc(40px + var(--top));
      padding: calc(10px + var(--top)) 16px 0;
    }
    header + iframe { padding-top: 0; height: calc(100% - 40px - var(--top)); }
  }
</style>
<nav><a href="/lovelace">Overview</a> <a href="PANEL">Artwall</a></nav>
<main><header>Artwall</header></main>
<home-assistant hidden></home-assistant>
<script>
  document.querySelector("home-assistant").hass = { config: { language: "HOUSE" } };
  const main = document.querySelector("main");
  let frame = null, subscribed = false, shown = null;
  const inset = (name) => getComputedStyle(main).getPropertyValue(name).trim();
  const send = () => frame.contentWindow.postMessage({
    type: "home-assistant/properties", narrow: innerWidth <= 870,
    route: { prefix: "PANEL", path: location.pathname.slice("PANEL".length) },
    safeAreaInsets: {
      top: inset("--top"), right: inset("--right"),
      bottom: inset("--bottom"), left: inset("--beside"),
    },
  }, "*");
  const update = () => {
    const before = shown;
    shown = location.pathname;
    if (shown === before) return;
    if (!shown.startsWith("PANEL")) {
      frame?.remove(); frame = null; subscribed = false;
    } else if (!frame) {
      frame = document.createElement("iframe");
      frame.title = "Artwall"; frame.src = "INGRESS/";
      main.append(frame);
    } else if (subscribed) setTimeout(send);
  };
  addEventListener("popstate", update);
  addEventListener("resize", () => { if (subscribed) send(); });
  addEventListener("message", (event) => {
    if (event.source !== frame?.contentWindow) return;
    const { type, path, options, handleSafeArea } = event.data;
    if (type === "home-assistant/subscribe-properties") {
      subscribed = true;
      frame.classList.toggle("handle-safe-area", !!handleSafeArea);
      send();
    }
    if (type === "home-assistant/navigate") {
      history[options?.replace ? "replaceState" : "pushState"](null, "", path);
      update();
    }
  });
  document.querySelector("nav").addEventListener("click", (event) => {
    event.preventDefault();
    history.pushState(null, "", event.target.getAttribute("href"));
    update();
  });
  update();
</script>""".replace("PANEL", PANEL).replace("INGRESS", PREFIX)


def app_streams() -> bool:
    """Tell whether Artwall's configuration has the Supervisor stream to it."""
    config = yaml.safe_load(_CONFIG.read_text(encoding="utf-8"))
    return config.get("ingress_stream") is True


def _fully_decoded(text: str) -> str:
    while (decoded := unquote(text)) != text:
        text = decoded
    return text


@web.middleware
async def _refuse_attacks(
    request: web.Request,
    handler: Callable[[web.Request], Awaitable[web.StreamResponse]],
) -> web.StreamResponse:
    address = f"{request.path}?{request.query_string}"
    if any(letter in address for letter in "\t\r\n") or _ATTACKS.search(
        _fully_decoded(address)
    ):
        raise web.HTTPBadRequest
    return await handler(request)


class _Gateway:
    """Core and the Supervisor, which both pass a request on."""

    def __init__(self, artwall: str, streams: bool) -> None:
        self._artwall = artwall
        self._streams = streams
        self.own = ""
        self.session: ClientSession | None = None

    async def core(self, request: web.Request) -> web.StreamResponse:
        path = quote(request.match_info["path"])
        url = URL(self.own).join(URL(f"/ingress/{TOKEN}/{path}"))
        if not url.path.startswith(f"/ingress/{TOKEN}/"):
            raise web.HTTPBadRequest
        body = request.content if request.method not in ("GET", "HEAD") else None
        added = {"X-Ingress-Path": PREFIX}
        return await self._or_bad_gateway(self._pass_on(request, url, added, body))

    async def supervisor(self, request: web.Request) -> web.StreamResponse:
        streamed = self._streams and request.method == "POST"
        # Refuses more than the application takes at once, with status 413.
        body = request.content if streamed else await request.read()
        url = f"{self._artwall}/{request.match_info['path']}"
        return await self._or_bad_gateway(self._pass_on(request, url, {}, body))

    @staticmethod
    async def _or_bad_gateway(
        passing: Awaitable[web.StreamResponse],
    ) -> web.StreamResponse:
        try:
            return await passing
        except ClientError as error:
            raise web.HTTPBadGateway from error

    async def _pass_on(
        self,
        request: web.Request,
        url: URL | str,
        added: dict[str, str],
        body: StreamReader | bytes | None,
    ) -> web.StreamResponse:
        assert self.session is not None
        left_out = {"content-length", "transfer-encoding", "accept-encoding"}
        headers = {
            name: value
            for name, value in request.headers.items()
            if name.lower() not in left_out
        }
        async with self.session.request(
            request.method,
            url,
            headers=headers | added,
            params=request.query,
            data=body,
            allow_redirects=False,
        ) as answer:
            kept = {
                name: value
                for name, value in answer.headers.items()
                if name.lower() not in _KEPT_FROM_ANSWER
            }
            if answer.status in (204, 304):  # Both send an empty answer whole.
                return web.Response(status=answer.status, headers=kept)
            passed = web.StreamResponse(status=answer.status, headers=kept)
            passed.content_type = answer.content_type
            # A page that is left closes its connections, also halfway.
            with suppress(ConnectionResetError):
                await passed.prepare(request)
                async for data, _ in answer.content.iter_chunks():
                    await passed.write(data)
            return passed


@dataclass(frozen=True)
class Languages:
    """The language of Home Assistant itself, and that of the person who looks."""

    house: str = "en"
    person: str = "en"


ENGLISH = Languages()


async def _start(gateway: _Gateway, languages: Languages) -> web.AppRunner:
    page = _PAGE.replace("HOUSE", languages.house).replace("PERSON", languages.person)

    async def answer(_: web.Request) -> web.Response:
        return web.Response(text=page, content_type="text/html")

    app = web.Application(middlewares=[_refuse_attacks], client_max_size=_MOST_AT_ONCE)
    app.router.add_route("*", f"{PREFIX}/{{path:.*}}", gateway.core)
    app.router.add_route("*", f"/ingress/{TOKEN}/{{path:.*}}", gateway.supervisor)
    app.router.add_get("/lovelace", answer)
    app.router.add_get(f"{PANEL}{{path:.*}}", answer)
    runner = web.AppRunner(app, access_log=None, shutdown_timeout=0)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    host, port = runner.addresses[0][:2]
    gateway.own = f"http://{host}:{port}"
    gateway.session = ClientSession(
        timeout=ClientTimeout(total=None), auto_decompress=False
    )
    return runner


async def _stop(gateway: _Gateway, runner: web.AppRunner) -> None:
    """Stop, also while pages that are still open follow live updates."""
    others = asyncio.all_tasks() - {asyncio.current_task()}
    for task in others:
        task.cancel()
    if others:
        await asyncio.wait(others, timeout=2)
    assert gateway.session is not None
    await gateway.session.close()
    await runner.cleanup()


@dataclass(frozen=True)
class HomeAssistant:
    """Where a browser finds both."""

    url: str
    server: str
    """Artwall itself, for what a test arranges through its API."""
    app: Server
    """The same, to stop it and start it again."""

    @property
    def panel(self) -> str:
        """The page with the sidebar, and Artwall in its frame."""
        return self.url + PANEL

    @property
    def artwall(self) -> str:
        """Artwall as the frame loads it, without a page around it."""
        return self.url + PREFIX


@contextmanager
def home_assistant(
    art_root: Path,
    data_dir: Path,
    wikidata: str = NOWHERE,
    *,
    languages: Languages = ENGLISH,
    **options: bool,
) -> Iterator[HomeAssistant]:
    """Run Artwall as an app behind the stand-in."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()

    def wait_for(work: Coroutine[Any, Any, T]) -> T:
        return asyncio.run_coroutine_threadsafe(work, loop).result(timeout=10)

    behind = {"INGRESS_GATEWAY": "127.0.0.1"}
    with restartable_server(
        art_root, data_dir, wikidata, environment=behind, **options
    ) as app:
        gateway = _Gateway(app.url, app_streams())
        runner = wait_for(_start(gateway, languages))
        try:
            yield HomeAssistant(gateway.own, app.url, app)
        finally:
            wait_for(_stop(gateway, runner))
            loop.call_soon_threadsafe(loop.stop)
            thread.join(timeout=5)
