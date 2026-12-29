"""The words of English."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords, Writing, YearWords

WORDS = LanguageWords(
    called="English",
    usual=(
        "the, of, and, to, is, was, it, that, for, with, as, his, her, on, are,"
        " this, by, from, at, which, its, their, they, but, not, has, you, who,"
        " were, in, a, an, he, she, have"
    ),
    by_another={
        "after": "after",
        "assistant": "assistant, assistants",
        "circle": "circle",
        "copy": "copy",
        "copyist": "copyist",
        "follower": "follower, followers",
        "imitator": "imitator, imitators, imitation",
        "manner": "manner",
        "pupil": "pupil, pupils",
        "school": "school",
        "studio": "studio",
        "style": "style",
        "workshop": "workshop",
    },
    unsure="attributed, possibly, probably",
    elder="elder",
    younger="younger",
    nobody="anonymous, artist, maker, painter, unidentified, unknown",
    beside_nobody="author, master",
    joining="of, the",
    small="a, an, and, at, by, for, from, in, near, of, on, or, the, to, with",
    pictures="painting",
    untitled="untitled",
    kinds=(
        "composition, head, landscape, life, nature, portrait, scene, self, still,"
        " study, view"
    ),
    versions={
        "copy": "copy",
        "replica": "replica",
        "reproduction": "reproduction",
        "sketch": "sketch",
        "study": "study",
        "variant": "variant",
        "version": "version",
    },
    numbering="no, number, opus, plate",
    years=YearWords(
        decade="",
        century="century, centuries",
        in_a_year=(
            "in, since, circa, ca, c, anno, dated, year, spring, summer,"
            " autumn, winter, january, february, march, april, may, june, july,"
            " august, september, october, november, december"
        ),
    ),
    without_description=(
        "see also, references, notes, notes and references, references and notes,"
        " footnotes, citations, works cited, sources, bibliography, further reading,"
        " external links, external link"
    ),
    folders=(
        "art, artist, artists, collection, download, downloads, file, files,"
        " folder, frame, image, images, miscellaneous, more, new, old, other,"
        " others, painting, paintings, photo, photos, picture, pictures,"
        " private, various, wall, work, works"
    ),
    writing=Writing(
        on_a_label="without “I” or “you”",
        to_the_user="with “I” and “you”",
        marks=("“", "”"),
        translating="translation, translations, translated, translate, translating",
        announcing=(
            "here is, here’s, here are, below is, i have, i’ve, i,"
            " sorry, i’m sorry, note, as requested, sure, certainly, of course"
        ),
    ),
)
