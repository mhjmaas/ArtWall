"""What the addresses of matches lead to, as the sources write them."""

from __future__ import annotations

import pytest

from artwall.lookup.linked.pages import article_in, item_in, object_in
from artwall.lookup.sources.source import WikidataSites

SITES = WikidataSites(
    "https://www.wikidata.org",
    "https://commons.wikimedia.org",
    "https://{language}.wikipedia.org",
)


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("https://www.wikidata.org/wiki/Q219831", "Q219831"),
        ("https://www.wikidata.org/wiki/Q0", None),
        ("https://www.wikidata.org/wiki/Property:P170", None),
        # Larger than any item, for which Wikidata refuses the whole request.
        ("https://www.wikidata.org/wiki/Q99999999999", None),
        ("https://wikidata.example/wiki/Q219831", None),
    ],
)
def test_a_page_of_wikidata_is_an_item(link: str, expected: str | None) -> None:
    assert item_in(link, SITES) == expected


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        (
            "https://en.wikipedia.org/wiki/The_Milkmaid_%28Vermeer%29",
            ("enwiki", "The Milkmaid (Vermeer)"),
        ),
        ("https://nl.m.wikipedia.org/wiki/De_Nachtwacht", ("nlwiki", "De Nachtwacht")),
        ("https://fr.wikipedia.org/wiki/Le_D%C3%AEner#Notes", ("frwiki", "Le Dîner")),
        (
            "https://zh-min-nan.wikipedia.org/wiki/A",
            ("zh_min_nanwiki", "A"),
        ),
        ("https://www.wikipedia.org/wiki/A", None),
        ("https://en.wikipedia.org/", None),
    ],
)
def test_an_article_has_a_wikipedia_and_a_title(
    link: str, expected: tuple[str, str] | None
) -> None:
    assert article_in(link, SITES) == expected


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        ("SK-C-5--3137deb45cd7765f9a76084a16c99544", "SK-C-5"),
        ("RP-P-OB-101.116--b14f93e86d215c833e657b5fa7498f1f", "RP-P-OB-101.116"),
        ("4", "4"),
        ("", None),
    ],
)
def test_a_page_of_the_rijksmuseum_has_the_number_of_the_work(
    page: str, expected: str | None
) -> None:
    link = f"https://www.rijksmuseum.nl/en/collection/object/{page}"
    assert object_in(link) == expected
