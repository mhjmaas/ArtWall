"""Walking through the screens of a place, in English and in each other language."""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, Request
from playwright.sync_api import Error as PlaywrightError

from artwall.languages.offered import ENGLISH, OFFERED
from pages.language import speak
from support.waiting import next_frames, wait_until
from walk.looking import WATCH_TYPING, Found, Looked, look_at, problems
from walk.place import WINDOWS, Place, Screen, Stage, Visit
from walk.same_words import same_words

PICTURES = Path(__file__).with_name("pictures")
"""The pictures of every screen, by place, for somebody to look through."""

OTHERS = [language for language in OFFERED if language != ENGLISH]


def walk(
    browser: Browser, place: Place, tmp_path: Path, pictures: Path = PICTURES
) -> list[str]:
    """Go to every screen of a place, and return all that is wrong with them. A
    picture of each is kept, in each language and at each width."""
    kept = pictures / place.name
    shutil.rmtree(kept, ignore_errors=True)
    kept.mkdir(parents=True)
    found: list[str] = []
    with place.opened(tmp_path) as stage:
        for screen in place.screens:
            width = screen.widths[-1]
            page = browser.new_page(
                base_url=stage.url,
                viewport={"width": width, "height": WINDOWS[width]},
            )
            page.add_init_script(WATCH_TYPING)
            speak(page, ENGLISH)
            told = _look_through(page, stage, screen, place.names, kept)
            found += [f"{place.name}/{screen.name} {problem}" for problem in told]
            page.close()
    return found


def _look_through(
    page: Page, stage: Stage, screen: Screen, names: Sequence[str], pictures: Path
) -> list[str]:
    """Go to a screen, and return what is wrong with it in every other language."""
    visit = Visit(page, stage)
    quiet = _Quiet(visit)
    picture = f"{pictures / screen.name}-{{}}-{{}}.jpg"
    told: list[str] = []
    try:
        screen.way(visit)
        english = _looked(page, quiet, screen, picture.format("{}", ENGLISH))
        in_forms = _names(page)
        for language in OTHERS:
            speak(page, language)
            if visit.again:
                visit.again()
            other = _looked(page, quiet, screen, picture.format("{}", language))
            known, same = {*names, *_names(page)}, same_words(language)
            found = Found()
            for width in screen.widths:
                found.add(
                    width,
                    *problems(english[width], other[width], known, same, in_forms),
                )
            told += [f"in {OFFERED[language]} {line}" for line in found.lines()]
    except (AssertionError, PlaywrightError) as error:
        page.screenshot(path=pictures / f"{screen.name}-not-there.jpg", type="jpeg")
        told.append(f"was not reached: {str(error).strip()}")
    return told


def _looked(
    page: Page, quiet: _Quiet, screen: Screen, picture: str
) -> dict[int, Looked]:
    """Look at the page at each width, starting with the one that it has."""
    looked = {}
    size = page.viewport_size
    assert size
    for width in sorted(screen.widths, key=lambda width: width != size["width"]):
        page.set_viewport_size({"width": width, "height": WINDOWS[width]})
        quiet.wait()
        looked[width] = look_at(page)
        page.screenshot(
            path=picture.format(width), type="jpeg", quality=80, full_page=True
        )
    return looked


def _names(page: Page) -> set[str]:
    """Return what the art, its folders and files, the lists, the sources, and the
    Frames are called in the language of Artwall."""

    def told(path: str) -> Any:
        return page.request.get(path).json()

    names: set[str] = set()
    for work in told("/api/art")["items"]:
        path = Path(work["relative_path"])
        names |= {work["title"], work["artist"] or "", path.name, *path.parts}
        names |= {str(path), str(path.parent)}
    for entries in told("/api/lists").values():
        names |= {word for one in entries for word in (one["name"], one["description"])}
    names |= {one["name"] for one in told("/api/saved-searches")["items"]}
    names |= {one["name"] for one in told("/api/sources")["sources"]}
    names |= {one["name"] for one in told("/api/frames")["frames"]}
    return names


class _Quiet:
    """Knows what a page still asks the server for."""

    def __init__(self, visit: Visit) -> None:
        self._visit = visit
        self._asked: set[Request] = set()
        page = visit.page
        self._heard = 0
        page.on("request", self._ask)
        page.on("requestfinished", self._answered)
        page.on("requestfailed", self._answered)

    def _ask(self, request: Request) -> None:
        # The events of the server never end.
        if request.resource_type != "eventsource":
            self._heard += 1
            self._asked.add(request)

    def _answered(self, request: Request) -> None:
        self._heard += 1
        self._asked.discard(request)

    def _has_all(self) -> bool:
        """Look again when anything came in meanwhile: the page may have more to ask
        after an answer, such as the filters of a wall that has changed."""
        heard = self._heard
        next_frames(self._visit.page, 3)
        return heard == self._heard and self._asked <= self._visit.held

    def wait(self) -> None:
        """Wait until the page has everything that it asked for, and shows it. One that
        never gets an answer is no screen to look at, unless it is there to wait."""
        page = self._visit.page
        page.evaluate("document.fonts.ready.then(() => null)")
        try:
            wait_until(page, self._has_all, "every answer")
        except AssertionError:
            waits = sorted(one.url for one in self._asked - self._visit.held)
            raise AssertionError(f"Nothing answered {', '.join(waits)}") from None
