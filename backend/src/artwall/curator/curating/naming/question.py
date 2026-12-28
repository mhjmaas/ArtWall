"""What the Curator is asked about the title and the artist's name of a work in its
language."""

from __future__ import annotations

from artwall.artworks.origins import FILE
from artwall.curator.curating.naming.settling import Called
from artwall.curator.curating.naming.titles import KnownTitle
from artwall.curator.writing import called as called_language
from artwall.languages.offered import NOT_KNOWN

TITLE = (
    "Give as title what the label in a museum would say in {language}: one of"
    " titles_to_choose_from, “{original}” when people leave it as it is there, or else"
    " a translation of it."
)
LACKS_TITLE = "This work has no title in {language} yet. "
LANGUAGE = (
    "Nobody told which language the title “{original}” is in. Give the code of that"
    " language as title_language."
)
WHEN_ANOTHER = " When that is not {language}, the work needs a title in it as well. "
ARTIST = (
    "Give as artist_name how people write “{artist}” in {language}, also when that is"
    " the same."
)
SAVED_WITHOUT = (
    " Save the details again with everything else the same, and with that. Artwall only"
    " takes over those."
)
MOST_TITLES = 20


def what_to_ask(names: Called, language: str) -> str:
    """Return what to ask about the names of a work, or nothing."""
    parts = []
    if names.lacks_language:
        parts.append(LANGUAGE + (WHEN_ANOTHER + TITLE if names.lacks_title else ""))
    elif names.lacks_title:
        parts.append(LACKS_TITLE + TITLE)
    if names.lacks_name_of:
        parts.append(ARTIST)
    return " ".join(parts).format(
        language=called_language(language),
        original=names.original,
        artist=names.lacks_name_of,
    )


def to_choose_from(names: Called) -> dict[str, object]:
    """Return the titles that the sources and the file have, when the work lacks one."""
    if not names.lacks_title or not names.known:
        return {}
    # That of the file is always there, however many languages a source has.
    of_file = [one for one in names.known if one.origin == FILE]
    of_sources = [one for one in names.known if one.origin != FILE]
    shown = [*of_sources[: MOST_TITLES - len(of_file)], *of_file]
    return {"titles_to_choose_from": [_as_told(one) for one in shown]}


def _as_told(title: KnownTitle) -> dict[str, str]:
    language = {} if title.language == NOT_KNOWN else {"language": title.language}
    return {
        "title": title.text,
        **language,
        "from": title.origin.name or "the user's file",
    }
