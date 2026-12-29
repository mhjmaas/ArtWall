"""The step to structure 16, in which what the Curator did is kept as codes and no words
that a user reads.

It knows the sentences of every release, also those that are gone since. They never
change, because catalogs have them.
"""

from __future__ import annotations

import json
import re
import sqlite3

from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.upgrades.step_reasons import REASONS
from artwall.core.codes import ToldCode
from artwall.core.known_sentences import Known, KnownSentences

# A work of art of the user, and a result. Without a title, each has a code of its own.
_WORK = r"“(?P<title>.+)”"
_UNTITLED = r"(?:a work without a title|“”)"  # The second in the first releases.
_RESULT = r"“(?P<title>.*)”"
_UNTITLED_RESULT = r"“a result”"
_COMPARED = r"Compared the picture with (?P<others>\d+) others?"
_FACT = "(?:title|artist|year)"
# "the title and artist from museum.example", once for each website.
_TAKEN = re.compile(
    rf"the ({_FACT}(?:(?:, and |, | and ){_FACT})*) from (\S+?)(?=,? |$)"
)


def _taken(text: str) -> list[dict[str, object]]:
    return [
        {"facts": re.findall(_FACT, facts), "site": site}
        for facts, site in _TAKEN.findall(text)
    ]


def _sites(text: str) -> list[str]:
    return re.split(r", | and ", text)


_DONE = [
    Known("folders-looked-through", r"Looked through the art folders"),
    Known("works-found", r"Found (?P<works>no|\d+) works?"),
    Known("works-found-for", r"Found (?P<works>no|\d+) works? for “(?P<words>.*)”"),
    Known("lists-read", r"Read the lists"),
    Known("untitled-details-read", rf"Read the details of {_UNTITLED}"),
    Known("details-read", rf"Read the details of {_WORK}"),
    Known("untitled-looked-at", rf"Looked at the picture of {_UNTITLED}"),
    Known("picture-looked-at", rf"Looked at the picture of {_WORK}"),
    Known(
        "untitled-result-looked-at",
        rf"Looked at the picture of {_UNTITLED_RESULT} from (?P<source>.+)",
    ),
    Known(
        "result-looked-at", rf"Looked at the picture of {_RESULT} from (?P<source>.+)"
    ),
    Known("web-searched", r"Searched the web for “(?P<words>.*)”"),
    Known("source-searched", r"Searched (?P<source>.+?) for “(?P<words>.*)”"),
    Known("work-recognized", r"Recognized the work in a picture from (?P<source>.+)"),
    Known(
        "artist-looked-through",
        r"Looked through (?P<works>\d+) works? by"
        r" (?P<artist>.+) in (?P<source>.+)",
    ),
    Known(
        "artist-without-works", r"Found no works by (?P<artist>.+) in (?P<source>.+)"
    ),
    Known(
        "no-source-lists-artist",
        r"Found no source that lists works by"
        r" (?P<artist>.+)",
    ),
    Known("pictures-compared", _COMPARED),
    Known("pictures-compared-in-part", rf"{_COMPARED}, with (?P<left>\d+) left"),
    Known("pictures-compared-and-recognized", rf"{_COMPARED}, and recognized the work"),
    Known(
        "nothing-more-about-untitled",
        rf"Found nothing more about {_UNTITLED_RESULT} in Wikipedia",
    ),
    Known("nothing-more-about", rf"Found nothing more about {_RESULT} in Wikipedia"),
    Known("read-about-untitled", rf"Read about {_UNTITLED_RESULT} in (?P<source>.+)"),
    Known("read-about", rf"Read about {_RESULT} in (?P<source>.+)"),
    Known(
        "work-recognized-on-web",
        r"Recognized the work in (?:a picture|pictures) on (?P<sites>.+)",
        read=_sites,
    ),
    Known("page-read", r"Read a page on (?P<site>.+)"),
    Known("facts-taken", r"Took (?P<taken>the .+)", read=_taken),
    Known("untitled-details-saved", rf"Saved the details of {_UNTITLED}"),
    Known("details-saved", rf"Saved the details of {_WORK}"),
    Known(
        "untitled-waits-for-wikiart",
        rf"Saved nothing yet: {_UNTITLED} waits until WikiArt can be asked again",
    ),
    Known(
        "work-waits-for-wikiart",
        rf"Saved nothing yet: {_WORK} waits until WikiArt can"
        r" be asked again",
    ),
    Known(
        "goes-on-without-wikiart",
        r"Goes on without WikiArt: WikiArt was asked as"
        r" often as it allows in an hour\.",
    ),
    Known(
        "pictures-switched-off",
        r"Works without pictures, because “Show it the"
        r" pictures” is off",
    ),
    Known(
        "pictures-missed-in-test",
        r"Works without pictures, because the model did not"
        r" pass “It can see pictures”",
    ),
    Known(
        "pictures-not-tested",
        r"Works without pictures, because the model could not be"
        r" tested",
    ),
    # Gone since 0.2.0, and since 0.4.0.
    Known(
        "pictures-compared-and-close",
        rf"{_COMPARED}, and found one that is very"
        r" close",
    ),
    Known(
        "description-looked-for",
        r"Looked for a description of “(?P<title>.*)” in"
        r" WikiArt",
    ),
    Known(
        "no-description-found", r"Found no description of “(?P<title>.*)” in WikiArt"
    ),
    Known(
        "no-other-source",
        r"Found no other source than (?P<source>WikiArt|Wikipedia)"
        r" to search",
    ),
]

_COULD_NOT = [
    Known("sources-not-searched", r"Could not search the sources", then_why=True),
    Known("web-not-searched", r"Could not search the web", then_why=True),
    Known("source-not-searched", r"Could not search (?P<source>.+)", then_why=True),
    Known("works-not-listed", r"Could not list works in (?P<source>.+)", then_why=True),
    Known("artist-not-listed", r"Could not list an artist’s works", then_why=True),
    Known("own-picture-not-looked-at", r"Could not look at a picture", then_why=True),
    Known("result-not-looked-at", r"Could not look at a found picture", then_why=True),
    Known("pictures-not-compared", r"Could not compare pictures", then_why=True),
    Known(
        "article-not-read",
        r"Could not read about this work in Wikipedia",
        then_why=True,
    ),
    Known("page-not-read", r"Could not read a page", then_why=True),
    # Gone since 0.4.0.
    Known(
        "description-not-looked-for",
        r"Could not look for a description in WikiArt",
        then_why=True,
    ),
    Known(
        "asked-for-nothing-there",
        r"Asked for something that is not there, and tries"
        r" another way",
    ),
    Known(
        "details-not-accepted",
        r"The details did not pass Artwall’s check, so the"
        r" Curator corrects them",
    ),
    Known(
        "wikiart-too-early",
        r"Wanted to ask WikiArt, which comes after the other"
        r" sources",
    ),
    Known(
        "wikipedia-too-early",
        r"Wanted to ask Wikipedia, which comes after the other"
        r" sources",
    ),
    Known("web-too-early", r"Wanted to search the web, which comes after the sources"),
]

STEPS = KnownSentences([*_DONE, *_COULD_NOT], REASONS)


def make_steps_codes(connection: sqlite3.Connection) -> None:
    """Change the steps of every artwork, also of the missing ones. What is no sentence of
    a release stays as it is."""
    for table in ARTWORK_TABLES:
        kept = connection.execute(
            f"SELECT id, curator_steps FROM {table} WHERE curator_steps != '[]'"
        ).fetchall()
        connection.executemany(
            f"UPDATE {table} SET curator_steps = ? WHERE id = ?",
            [(json.dumps(_present(json.loads(steps))), id_) for id_, steps in kept],
        )


def _present(steps: list[str]) -> list[ToldCode | str]:
    return [STEPS.told(step) or step for step in steps]
