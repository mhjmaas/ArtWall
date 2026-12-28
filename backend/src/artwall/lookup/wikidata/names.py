"""The names of an item of Wikidata in each language: its labels, and the titles of the
articles of Wikipedia about it.

A label can only repeat the original title, or describe a painting, where the article has
the title that people use. A label with the code mul counts for every language without
one of its own.
"""

from __future__ import annotations

import re

from artwall.languages.offered import ENGLISH, NOT_KNOWN, OFFERED, main_part
from artwall.lookup.wikidata.asking import value_at

FOR_ALL = "mul"
_WITH_ARTICLE = tuple(one for one in OFFERED if one != ENGLISH)
"""The languages in which the title of the article goes first. In English the label
does, because Artwall always showed that one."""
ARTICLES = "|".join(f"{language}wiki" for language in _WITH_ARTICLE)
"""The Wikipedias of which the titles are asked for, as the API names them. An item can
have articles in 100 languages."""
_IN_PARENTHESES = re.compile(r"\s*\([^()]*\)\s*$")


def shown_label(item: object) -> tuple[str, str]:
    """Return the label in English, or else the one for all languages, or else the first
    that there is, after its language. Both are empty without any."""
    labels = _labels(item)
    for code in (ENGLISH, FOR_ALL, *labels):
        if code in labels:
            return _language_of(code), labels[code]
    return "", ""


def label_of(item: object) -> str:
    """Return the label that shows, which is the English one if there is one."""
    return shown_label(item)[1]


def labels_of(item: object) -> list[str]:
    """Return the labels in every language, each once."""
    return list(dict.fromkeys(_labels(item).values()))


def titles_of(item: object) -> dict[str, str]:
    """Return the titles of a work by language, the one that shows first. All that
    Wikidata has are there, so that it can be told which of them are the same."""
    language, title = shown_label(item)
    if not title:
        return {}
    titles = {language: title}
    for one in _WITH_ARTICLE:
        if article := _article_of(item, one):
            titles.setdefault(one, article)
    for code, label in _labels(item).items():
        if code == main_part(code):
            titles.setdefault(_language_of(code), label)
    for code, label in _labels(item).items():
        titles.setdefault(_language_of(code), label)
    return titles


def names_of(item: object) -> dict[str, str]:
    """Return the names of an artist in the languages that Artwall offers, the one that
    shows first, which can be in another one."""
    language, name = shown_label(item)
    if not name:
        return {}
    labels = _labels(item)
    names = {ENGLISH if language == NOT_KNOWN else language: name}
    for one in OFFERED:
        article = _article_of(item, one) if one in _WITH_ARTICLE else ""
        if own := article or labels.get(one) or labels.get(FOR_ALL):
            names.setdefault(one, own)
    return names


def _labels(item: object) -> dict[str, str]:
    labels = value_at(item, "labels")
    return {
        code: text
        for code, label in (labels.items() if isinstance(labels, dict) else ())
        if isinstance(text := value_at(label, "value"), str) and text.strip()
    }


def _article_of(item: object, language: str) -> str:
    """Return the title of the article in a language, without what only tells it from
    others, as in "Het slavenschip (Turner)"."""
    title = value_at(item, "sitelinks", f"{language}wiki", "title")
    return _IN_PARENTHESES.sub("", title).strip() if isinstance(title, str) else ""


def _language_of(code: str) -> str:
    return NOT_KNOWN if code == FOR_ALL else main_part(code)
