"""Which codes have a reason in the words of the Curator."""

from __future__ import annotations

from artwall.artworks.reasons import as_told, with_language
from artwall.core.codes import ToldCode, known_codes


def test_every_code_with_a_reason_keeps_its_language() -> None:
    """A code that another one has as its why is no reason."""
    for code, values in known_codes().items():
        kept = with_language(ToldCode(code=code, values=dict(values)), "nl")
        if isinstance(values.get("why"), str):
            assert kept["values"]["why"] == {"nl": values["why"]}
        assert as_told(kept, "en") == {"code": code, "values": values}
