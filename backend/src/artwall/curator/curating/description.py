"""The description that the Curator rewrites from a source's, and what it has to keep
to."""

from __future__ import annotations

from artwall.artworks.origins import Origin
from artwall.curator.curating.advice import LOOK_AT_BOTH
from artwall.curator.curating.given import MAX_DESCRIPTION, Given
from artwall.curator.curating.matching.match import Match
from artwall.curator.curating.matching.results import found_in_task
from artwall.curator.curating.texts import MAX_ACCEPTED, plain, sentence_ends
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.curator.tools.references import reference_in
from artwall.curator.workbench import Workbench

FEWEST_SENTENCES, MOST_SENTENCES = 2, 4
SHORT = f"Write two to four sentences, at most {MAX_DESCRIPTION} characters."
CUT = (
    f"Your description had more than {MAX_DESCRIPTION} characters or four sentences, so"
    " Artwall kept only its first {kept} sentences."
)
FROM_WHERE = "Say which result the description is rewritten from."
COMPARE_FIRST = (
    f"This work of WikiArt can be another one. {LOOK_AT_BOTH} Use its description only"
    " when it is the same work."
)
NOT_THE_MATCH = "Rewrite a description only from the result that is the same work."
FIND_ONE = (
    " Use find_description with {reference}, the result that you save, and rewrite the"
    " description from a text that it finds. When it finds none, leave it out."
)
NOTHING_TO_REWRITE = "This result has no description. Write one only from a source's."


def described(
    workbench: Workbench, artwork_id: str, given: Given, match: Match | None
) -> tuple[str, Origin, str]:
    """Return a description that the Curator rewrote from the match, with an origin that
    names both, or refuse it: another result is another work. A text about the match is
    as good. One that is too long is cut after a whole sentence, and what comes last
    tells that, if it was."""
    if not given.description_from:
        raise RefusedError(NOT_ACCEPTED, FROM_WHERE)
    text_from = reference_in(workbench, given.description_from)
    if match is None:
        raise RefusedError(NOT_ACCEPTED, NOT_THE_MATCH)
    reference = match.found.reference
    if workbench.articles.get(text_from, text_from) != reference:
        what_helps = FIND_ONE.format(reference=reference)
        raise RefusedError(NOT_ACCEPTED, NOT_THE_MATCH + what_helps)
    compared = {artwork_id, text_from} <= workbench.looked_at
    if text_from in workbench.to_compare and not compared:
        raise RefusedError(NOT_ACCEPTED, COMPARE_FIRST)
    found = found_in_task(workbench, text_from)
    if not found.result.description:
        raise RefusedError(NOT_ACCEPTED, NOTHING_TO_REWRITE)
    text, cut = _short_enough(given.description or "")
    return text, Origin("curator", found.source.name, found.result.link), cut


def _short_enough(description: str) -> tuple[str, str]:
    """Return the whole sentences of a description that fit, with what to tell when that
    is not all of it. Refuse it when those are fewer than two."""
    if len(description) > MAX_ACCEPTED:
        # Without counting its sentences, which tells nothing about such a text.
        raise RefusedError(NOT_ACCEPTED, f"{_wrong(len(description))} {SHORT}")
    text = plain(description)
    ends = sentence_ends(text)
    fitting = [end for end in ends[:MOST_SENTENCES] if end <= MAX_DESCRIPTION]
    if len(fitting) < FEWEST_SENTENCES:
        raise RefusedError(NOT_ACCEPTED, f"{_wrong(len(text), len(ends))} {SHORT}")
    if len(text) <= MAX_DESCRIPTION and len(ends) <= MOST_SENTENCES:
        return text, ""
    return text[: fitting[-1]], CUT.format(kept=len(fitting))


def _wrong(characters: int, sentences: int = FEWEST_SENTENCES) -> str:
    """Tell what is wrong with a description: its length, that it has too few sentences,
    or both."""
    wrong = []
    if characters > MAX_DESCRIPTION:
        wrong.append(f"{characters:,} characters")
    if sentences < FEWEST_SENTENCES:
        wrong.append("1 sentence" if sentences else "no whole sentence")
    return f"It has {' and '.join(wrong)}."
