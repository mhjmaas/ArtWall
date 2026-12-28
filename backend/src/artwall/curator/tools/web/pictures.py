"""Choosing the pictures of what a search of the web found, and comparing them with
the user's work."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit

from artwall.core.codes import told
from artwall.curator.exceptions import CouldNotError
from artwall.curator.steps import UNREADABLE, Step, pictures_not_compared
from artwall.curator.tools.compared import (
    SEARCH_SECONDS,
    Users,
    remember_compared,
)
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.comparing import Close, compare
from artwall.lookup.results.picture import UnusablePictureError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.web.found import WebPicture
from artwall.lookup.web.sites import website
from artwall.lookup.web.words import words_in

MOST_COMPARED = 40
MOST_OF_A_PAGE = 6
_NO_WORK = ("logo", "icon", "flag", "avatar", "banner")
"""What the address of a picture has when it belongs to the website, not to its art."""
_NOT_COMPARED = (".svg", ".gif")


@dataclass
class Group:
    """The pictures of one page, or one picture without a page."""

    site: str
    pictures: tuple[WebPicture, ...]
    close: dict[str, Close] = field(default_factory=dict)
    """How close those that were compared are, by their addresses."""

    @property
    def best(self) -> tuple[WebPicture, Close] | None:
        """The picture that is the same work, or else the closest."""
        compared = [one for one in self.pictures if one.address in self.close]
        if not compared:
            return None
        best = max(compared, key=lambda one: _how_good(self.close[one.address]))
        return best, self.close[best.address]


def _how_good(close: Close) -> tuple[bool, float]:
    return close.same, close.closeness


def chosen(pictures: Iterable[WebPicture], searched_for: set[str]) -> list[WebPicture]:
    """Return the pictures of a page that can show the work: first those whose caption
    or address has the words that were searched for."""
    usable = [one for one in pictures if _can_be_art(one.address)]
    usable.sort(key=lambda one: -_shared(one, searched_for))
    return usable[:MOST_OF_A_PAGE]


def _can_be_art(address: str) -> bool:
    if urlsplit(address).path.lower().endswith(_NOT_COMPARED):
        return False
    return not any(word in address.lower() for word in _NO_WORK)


def _shared(picture: WebPicture, searched_for: set[str]) -> int:
    said = f"{picture.caption} {unquote(picture.address).replace('_', ' ')}"
    return len(searched_for & words_in(said))


async def compare_pictures(
    workbench: Workbench, groups: Sequence[Group], words: str, users: Users
) -> None:
    """Compare the pictures of several pages with the user's, and keep in each group how
    close they are. Every page gets its turn, so that one with many pictures does not
    take the time of the others."""
    record, picture = users
    searched_for = words_in(words)
    wanted = [(group, chosen(group.pictures, searched_for)) for group in groups]
    works = [
        (group, pictures[turn])
        for turn in range(MOST_OF_A_PAGE)
        for group, pictures in wanted
        if turn < len(pictures)
    ][:MOST_COMPARED]
    if not works:
        return
    workbench.doing(told("comparing-with-web"))
    results = [(website(group.site), _result(one.address)) for group, one in works]
    seconds = max(0.0, min(SEARCH_SECONDS, workbench.seconds_left() / 4))
    try:
        compared = await compare(
            picture, results, workbench.library.courtesy, seconds=seconds
        )
    except UnusablePictureError as error:
        raise CouldNotError(pictures_not_compared, UNREADABLE) from error
    remember_compared(workbench, record, results, compared)
    for close in compared.closest:
        group, one = works[close.number]
        group.close[one.address] = close


def _result(picture: str) -> SourceResult:
    return SourceResult(
        title=None,
        artist=None,
        year=None,
        style=None,
        description=None,
        tags=(),
        picture=picture,
        link=None,
    )


def recognized_on(sites: Sequence[str]) -> Step:
    """Tell on which websites the work was recognized, as the step that it took."""
    if len(sites) == 1:
        where = f"a picture on {sites[0]}"
    else:
        where = f"pictures on {', '.join(sites[:-1])} and {sites[-1]}"
    return Step(
        told("work-recognized-on-web", sites=list(sites)),
        f"Recognized the work in {where}",
    )
