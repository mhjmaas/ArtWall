"""Which codes have a reason in the words of the Curator."""

from __future__ import annotations

from artwall.artworks.reasons import as_told, in_language, with_language
from artwall.core.codes import ToldCode, known_codes

WHY = "Andere boten"


def test_every_code_with_a_reason_keeps_its_language() -> None:
    """A code that another one has as its why is no reason."""
    for code, example in known_codes().items():
        is_reason = isinstance(example.get("why"), str)
        values = {**example, "why": WHY} if is_reason else dict(example)
        kept = with_language(ToldCode(code=code, values=values), "nl")
        if is_reason:
            assert kept["values"]["why"] == {"nl": WHY}
        assert as_told(kept, "en") == {"code": code, "values": values}


def test_a_reason_that_clearly_tells_another_language_is_kept_in_that() -> None:
    english = "The boats are on the other side of the quay."

    assert in_language(english, "nl") == {"en": english}
    assert in_language("", "nl") == {}
