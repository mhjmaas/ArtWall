"""The short reasons that the Curator gives, each with its language: why no style fits,
why it disagrees with a recognized picture, and why a result is another work."""

from __future__ import annotations

from collections.abc import Mapping

from artwall.core.codes import ToldCode
from artwall.languages.showing import language_to_show
from artwall.languages.telling import written_in

Reason = Mapping[str, str]
"""What it says, by the codes of the languages. Empty when the Curator gave none."""

_WITH_A_REASON = frozenset(["no-style-fits", "curator-disagrees"])
_WHY = "why"


def in_language(why: str, language: str) -> Reason:
    """Return a reason of the Curator, who was asked to write in a language. One that
    clearly tells another is kept as one in that."""
    return {written_in(why, language): why} if why else {}


def reason_to_show(reason: Reason, chosen: str) -> str:
    """Return the words that show of a reason, by the rule for every text."""
    language = language_to_show(reason, chosen)
    return "" if language is None else reason[language]


def with_language(told: ToldCode, language: str) -> ToldCode:
    """Return a code as it is kept, when the Curator was asked to write in a language: a
    reason in it by the language that it is in."""
    if told["code"] not in _WITH_A_REASON:
        return told
    values = told["values"]
    return ToldCode(
        code=told["code"],
        values={**values, _WHY: in_language(values[_WHY], language)},
    )


def as_told(kept: ToldCode, chosen: str) -> ToldCode:
    """Return a code as it was told, with the words of a reason that show."""
    if kept["code"] not in _WITH_A_REASON:
        return kept
    values = kept["values"]
    return ToldCode(
        code=kept["code"],
        values={**values, _WHY: reason_to_show(values[_WHY], chosen)},
    )


def reason_in(kept: ToldCode) -> Reason:
    """Return the reason in a code as it is kept, which is empty for one without."""
    if kept["code"] not in _WITH_A_REASON:
        return {}
    reason: Reason = kept["values"][_WHY]
    return reason


def with_reason(kept: ToldCode, reason: Reason) -> ToldCode:
    """Return a code that is kept with another reason in it."""
    return ToldCode(code=kept["code"], values={**kept["values"], _WHY: reason})
