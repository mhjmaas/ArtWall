"""In which language the Curator writes: what its model is told about that, putting its
quotation marks right, and telling it which of its texts came in another one."""

from __future__ import annotations

from collections.abc import Iterable

from artwall.languages.codes import language_from
from artwall.languages.offered import ENGLISH
from artwall.languages.quotation_marks import with_own_marks
from artwall.languages.telling import Stray, stray_in, written_in
from artwall.languages.words.together import WORDS
from artwall.lookup.results.found_text import shortened

ABOUT_A_WORK = (
    "Write all that the user reads in {language}, also when what you read is in another"
    " language: the notes, your reasons, every new entry that you suggest, and a"
    " description if there is one. A description reads like a label in a museum,"
    " {on_a_label}. The notes are you talking to the user, {to_the_user}. {marks}"
)
ABOUT_LISTS = (
    "Write the name of each new entry, the sentences, and the reasons in {language},"
    " also when what you read is in another language. When you talk to the user, do it"
    " {to_the_user}. {marks}"
)
ONE_TEXT_TO_TRANSLATE = (
    "Translate the text below from {original} into {language}, for a label in a museum."
    " It has to read as if somebody wrote it in {language}, {on_a_label}. Leave nothing"
    " out, and add nothing. {marks}"
)
ABOUT_A_TRANSLATED_WORK = (
    "A description reads like a label in a museum, {on_a_label}, unless the user wrote"
    " it otherwise. The notes and the reasons are you talking to the user,"
    " {to_the_user}. {marks}"
)
MARKS = "Put titles between {} and {}."
MAX_SENTENCE = 100


def called(language: str) -> str:
    """Return the English name of a language, as the model is told it, or its code when
    Artwall has no words of it."""
    return WORDS[language].called if language in WORDS else language


def told_language(value: str) -> str:
    """Return the language that a model tells, as a code or by its name, or that it is
    not known."""
    named = {words.called.casefold(): code for code, words in WORDS.items()}
    return named.get(value.strip().casefold()) or language_from(value)


def told_about(line: str, language: str, original: str = ENGLISH) -> str:
    """Return one of the lines above for an offered language. Original is that of a text
    to translate."""
    writing = WORDS[language].writing
    if writing is None:
        raise ValueError(f"Nothing tells how to write in {language!r}")
    return line.format(
        language=called(language),
        original=called(original),
        on_a_label=writing.on_a_label,
        to_the_user=writing.to_the_user,
        marks=MARKS.format(*writing.marks),
    )


def as_written(text: str, language: str) -> str:
    """Return a text of the Curator, who was asked to write in a language, with the
    quotation marks of the language that it is in."""
    return with_own_marks(text, written_in(text, language))


def in_another_language(
    texts: Iterable[tuple[str, str]], language: str
) -> tuple[tuple[str, Stray], ...]:
    """Return the texts, each given after what it is called, that are clearly in another
    language, with what of them is."""
    return tuple(
        (name, stray) for name, text in texts if (stray := stray_in(text, language))
    )


def named(strays: Iterable[tuple[str, Stray]]) -> str:
    """Return how the model is told of texts in another language, each name once."""
    found: dict[str, str] = {}
    for name, stray in strays:
        where = called(stray.language)
        if stray.sentence:
            where += f" in “{shortened(stray.sentence, MAX_SENTENCE)}”"
        found.setdefault(name, f"{name} ({where})")
    return ", ".join(found.values())
