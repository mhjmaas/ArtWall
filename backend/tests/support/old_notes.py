"""Notes as a release stored them, with what is the Curator's and what Artwall told.

The sentences are from the code of the releases 0.1.0 to 0.5.2. Never change one: a catalog
can have it.
"""

from __future__ import annotations

from artwall.core.codes import ToldCode, told

Parts = tuple[str | None, list[ToldCode]]
WORDS = "The file name gives the title, and the museum lists this work."
SAW_BOTH = told("curator-saw-both-pictures")
SAW_NOT_BOTH = told("curator-saw-not-both-pictures")
FULL_TITLE = (
    "The file calls it “Winter”, and its full title is “Winter at Louveciennes”."
)
OTHER_TITLE = (
    "The file calls it “IMG 5”, but the picture is “The “Bridge” at Trouville”."
)
OTHERWISE = told(
    "file-calls-it-otherwise", own="IMG 5", other="The “Bridge” at Trouville"
)
ONLY_ARTWALL = (
    "Artwall’s comparison of the pictures confirmed it; the Curator did not see them."
)
STILL = "The match from before stays, and is still not confirmed."
SILENT = "did not answer, so this work is worth curating again."
SPENT = "The web searches for this month were used up, so this work is worth curating again."
NO_REASON = "but the Curator found no clear match and gave no reason."

GAVE_UP: dict[str, Parts] = {
    "The Curator took too long on this work three times.": (
        None,
        [told("gave-up-after-time")],
    ),
    "The Curator needed too many steps for this work three times.": (
        None,
        [told("gave-up-after-requests")],
    ),
    "The Curator’s answers about this work could not be used, three times.": (
        None,
        [told("gave-up-after-answers")],
    ),
    "Something went wrong with this work three times.": (
        None,
        [told("gave-up-after-errors")],
    ),
}

ONE_SENTENCE: dict[str, ToldCode] = {
    "Match not confirmed: Museum No. 1 gave no picture to compare.": told(
        "match-without-picture", source="Museum No. 1"
    ),
    "Match not confirmed: only art.salon gives this title.": told(
        "title-of-one-website", site="art.salon"
    ),
    (
        "A picture confirmed this match, but not the details that stay from an earlier"
        " one."
    ): told("earlier-details-not-confirmed"),
    STILL: told("earlier-match-not-confirmed"),
    (
        "Artwall recognized the work in a picture from Wikidata, but the Curator"
        " disagrees: The boats differ. So does the pier."
    ): told(
        "curator-disagrees",
        source="Wikidata",
        why="The boats differ. So does the pier.",
    ),
    f"Artwall recognized the work in a picture from The Met, {NO_REASON}": told(
        "curator-disagrees-without-reason", source="The Met"
    ),
    f"Rijksmuseum {SILENT}": told("sources-silent", sources=["Rijksmuseum"]),
    f"Wikidata and The Met {SILENT}": told(
        "sources-silent", sources=["Wikidata", "The Met"]
    ),
    f"Wikidata, WikiArt, and Tavily {SILENT}": told(
        "sources-silent", sources=["Wikidata", "WikiArt", "Tavily"]
    ),
    f"Wikidata, WikiArt, The Met, and others {SILENT}": told(
        "many-sources-silent", sources=["Wikidata", "WikiArt", "The Met"]
    ),
    SPENT: told("web-searches-were-spent"),
    "No style: It is a page of a letter": told(
        "no-style-fits", why="It is a page of a letter"
    ),
}
"""Those that stood after the Curator's words."""

APART: dict[str, Parts] = {
    **GAVE_UP,
    **{f"{WORDS} {said}": (WORDS, [code]) for said, code in ONE_SENTENCE.items()},
    # One sentence of old is two now.
    f"{WORDS} Match not confirmed: Artwall did not recognize your work in the"
    " picture from Wikidata. The Curator looked at both pictures and found it the same.": (
        WORDS,
        [told("match-not-recognized", source="Wikidata"), SAW_BOTH],
    ),
    f"{WORDS} Match not confirmed: Artwall did not compare your work with the"
    " picture from Wikidata, and the Curator did not look at both pictures.": (
        WORDS,
        [told("match-not-compared", source="Wikidata"), SAW_NOT_BOTH],
    ),
    # Before the words, and on both sides.
    f"{FULL_TITLE} {WORDS}": (
        WORDS,
        [
            told(
                "file-title-not-full",
                own="Winter",
                other="Winter at Louveciennes",
            )
        ],
    ),
    f"{OTHER_TITLE} {ONLY_ARTWALL} {WORDS} No style: None is close. All are later.": (
        WORDS,
        [
            OTHERWISE,
            told("only-artwall-compared"),
            told("no-style-fits", why="None is close. All are later."),
        ],
    ),
    f"{ONLY_ARTWALL} {WORDS}": (WORDS, [told("only-artwall-compared")]),
    # All that there can be after them, in its order.
    f"{WORDS} {STILL} Artwall recognized the work in a picture from Wikidata,"
    f" {NO_REASON} WikiArt {SILENT} {SPENT} No style: It is a letter.": (
        WORDS,
        [
            told("earlier-match-not-confirmed"),
            told("curator-disagrees-without-reason", source="Wikidata"),
            told("sources-silent", sources=["WikiArt"]),
            told("web-searches-were-spent"),
            told("no-style-fits", why="It is a letter."),
        ],
    ),
    # Nobody but Artwall says this, also after words without a full stop.
    f"It is by J. M. W. Turner {SPENT}": (
        "It is by J. M. W. Turner",
        [told("web-searches-were-spent")],
    ),
    # There was no room for the Curator's words.
    f"{OTHER_TITLE} {STILL}": (
        None,
        [OTHERWISE, told("earlier-match-not-confirmed")],
    ),
}
"""Those that come apart."""

WHOLE = [
    WORDS,
    "I found no style: the lists have none that is close.",
    "The lists have nothing that fits No style: It is a letter.",
    "No style: It is a letter.",
    "The match from before stays, and is still not confirmed. I looked at it again.",
    "The file calls it “Winter”, but the picture is “Snow”, which is the same place.",
    "The file calls it “Winter” and it is.",
    f"I searched for it everywhere Rijksmuseum {SILENT}",
    f"I searched. {'The museum of a very long name ' * 2}{SILENT}",
    f"I searched. A and B and C {SILENT}",
    f"I searched. WikiArt {SILENT[:-1]} tomorrow.",
    "Nothing clear. The Curator took too long on this work three times.",
    "Nothing clear. The Curator looked at both pictures and found it the same.",
    "Nothing clear. Match not confirmed.",
    "Nothing clear. Match not confirmed: Wikidata gave no picture.",
]
"""What only looks like it. All of it is the Curator's."""
