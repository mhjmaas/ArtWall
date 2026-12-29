"""Asking websites for pages and pictures: the pace, who is asking, and what they may
lead to."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest

from artwall.lookup.asking.client import SourceClient
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.asking.pace import Priority
from artwall.lookup.by_artist.comparing import compare
from artwall.lookup.exceptions import SourceBusyError, SourceError
from artwall.lookup.results.result import SourceResult
from artwall.lookup.web.client import read_page
from artwall.lookup.web.found import ReadPage
from artwall.lookup.web.sites import same_site, site_of, website
from support.fake_websites import Site, Websites, html, leading_to
from support.lookup_requests import CONTACT, NO_WIKIDATA
from support.paintings import as_file, brushwork

ARTVEE = "https://artvee.com/dl/die-welle/"


@pytest.fixture
def courtesy(tmp_path: Path, websites: Websites) -> Courtesy:
    """A polite guest of websites on this computer."""
    return Courtesy(tmp_path, NO_WIKIDATA, open_web=websites.open)


def read(courtesy: Courtesy, address: str = ARTVEE) -> ReadPage:
    return asyncio.run(read_page(address, courtesy))


def with_picture(address: str) -> SourceResult:
    return SourceResult("A lead", None, None, None, None, (), address, None)


def test_a_website_is_named_without_www() -> None:
    assert site_of("https://WWW.Artvee.com/dl/1") == "artvee.com"
    assert site_of("ftp://artvee.com") == ""
    assert website("artvee.com").id == "web:artvee.com"
    assert same_site("mdl.artvee.com", "artvee.com")
    assert same_site("nl.pinterest.com", "fr.pinterest.com")
    assert not same_site("notartvee.com", "artvee.com")
    assert not same_site("one.co.uk", "two.co.uk")


def test_a_page_is_read_once_and_kept(courtesy: Courtesy, websites: Websites) -> None:
    websites.sites[ARTVEE] = html(
        "<script>var x = 1</script><p>Oil on\u200b canvas</p>"
        "<figure><img src='/a.jpg' alt='A wave'><figcaption>Die Welle</figcaption>"
        "</figure><img data-src='b.jpg' src='data:image/gif;base64,R0'>",
        "Die Welle &ndash; Artvee",
    )
    page = read(courtesy)

    assert page.title == "Die Welle – Artvee"
    assert "Oil on canvas" in page.text
    assert "var x" not in page.text
    first, second = page.pictures
    assert (first.address, first.caption, first.on_page) == (
        "https://artvee.com/a.jpg",
        "Die Welle · A wave",
        True,
    )
    assert (second.address, second.caption) == (f"{ARTVEE}b.jpg", "")
    assert read(courtesy) == page
    assert websites.asked == [ARTVEE]


def test_words_that_stand_apart_on_a_page_stay_apart(
    courtesy: Courtesy, websites: Websites
) -> None:
    websites.sites[ARTVEE] = html(
        "<table><tr><td>Artist</td><td>Karl <b>Hage</b>meister</td></tr></table>"
        "<dl><dt>Year</dt><dd>1915</dd></dl><h5>Sale</h5>Lot 7",
        "Prints",
    )
    assert read(courtesy).text.split() == (
        "Prints Artist Karl Hagemeister Year 1915 Sale Lot 7".split()
    )


def test_a_page_can_have_another_encoding(
    courtesy: Courtesy, websites: Websites
) -> None:
    content = '<meta charset="iso-8859-1"><p>Finch à La Louvière</p>'
    websites.sites[ARTVEE] = Site(
        content.encode("latin-1"), headers={"Content-Type": "text/html"}
    )
    assert read(courtesy).text == "Finch à La Louvière"


def test_what_is_no_page_is_not_read(courtesy: Courtesy, websites: Websites) -> None:
    websites.sites[ARTVEE] = Site(b"%PDF", headers={"Content-Type": "application/pdf"})
    with pytest.raises(SourceError, match="something else"):
        read(courtesy)


def test_a_page_can_lead_to_another_website(
    courtesy: Courtesy, websites: Websites
) -> None:
    websites.sites[ARTVEE] = leading_to("https://art.salon/1")
    websites.sites["https://art.salon/1"] = html("Moved", "Moved")
    assert read(courtesy).address == "https://art.salon/1"


@pytest.mark.parametrize(
    "address",
    [
        "http://192.168.1.1/admin",
        "http://router.example/",
        "https://art.salon:8443/",
        "file:///etc/passwd",
    ],
)
def test_a_page_cannot_lead_home(
    courtesy: Courtesy, websites: Websites, address: str
) -> None:
    websites.names["192.168.1.1"] = ["192.168.1.1"]
    websites.names["router.example"] = ["93.184.215.14", "192.168.1.1"]
    websites.sites[ARTVEE] = leading_to(address)
    with pytest.raises(SourceError):
        read(courtesy)
    assert websites.asked == [ARTVEE]


def test_a_busy_website_is_not_waited_for(
    courtesy: Courtesy, websites: Websites
) -> None:
    websites.sites[ARTVEE] = Site(status=429, headers={"Retry-After": "600"})

    async def twice() -> None:
        for _ in range(2):
            with pytest.raises(SourceBusyError):
                await read_page(ARTVEE, courtesy)

    asyncio.run(asyncio.wait_for(twice(), 5))
    assert len(websites.requests) == 1


def test_different_websites_are_asked_at_the_same_time(
    courtesy: Courtesy, websites: Websites
) -> None:
    """One that is slow does not hold up the others."""
    painting = as_file(brushwork(1))
    slow = "https://slow.example/1.jpg"
    websites.sites[slow] = Site(painting, seconds=30)
    works = [(website("slow.example"), with_picture(slow))]
    for name in ("one", "two", "three"):
        address = f"https://{name}.example/1.jpg"
        websites.add_picture(address, painting)
        works.append((website(f"{name}.example"), with_picture(address)))

    compared = asyncio.run(compare(painting, works, courtesy, seconds=3))

    assert {one.number for one in compared.closest if one.same} == {1, 2, 3}
    assert compared.left == 1


def headers_for(courtesy: Courtesy, websites: Websites, address: str) -> dict[str, Any]:
    async def fetch() -> None:
        source = website("blog.example")
        async with SourceClient(source, courtesy, priority=Priority.CURATOR) as client:
            await client.fetch_picture(address)

    websites.add_picture(address, b"picture")
    asyncio.run(fetch())
    return dict(websites.requests[-1].headers)


def test_only_wikimedia_learns_who_is_asking(
    courtesy: Courtesy, websites: Websites
) -> None:
    courtesy.contact.set(CONTACT)
    commons = "https://upload.wikimedia.org/1.jpg"
    assert CONTACT in headers_for(courtesy, websites, commons)["user-agent"]
    for address in (
        "https://blog.example/1.jpg",
        "https://upload.wikimedia.org.sneaky.example/1.jpg",
    ):
        headers = headers_for(courtesy, websites, address)
        assert headers["user-agent"] == "Artwall"
        assert CONTACT not in str(headers)


def test_pictures_of_wikimedia_keep_its_pace(
    courtesy: Courtesy, websites: Websites
) -> None:
    commons = httpx.URL("https://upload.wikimedia.org/1.jpg")
    assert courtesy.pacer(website("blog.example"), commons).limits.per_minute == 200
    own = httpx.URL("https://blog.example/1.jpg")
    assert courtesy.pacer(website("blog.example"), own).limits.per_minute == 60
