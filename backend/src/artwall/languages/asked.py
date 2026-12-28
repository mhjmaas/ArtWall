"""The language that a request names."""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator

from artwall.core.codes import told
from artwall.core.form_input import problem
from artwall.languages.offered import OFFERED


def _checked(value: str) -> str:
    if value not in OFFERED:
        raise problem(told("language-not-offered"))
    return value


# For a field of a form, and for a parameter of a route.
AskedLanguage = Annotated[str, AfterValidator(_checked)]
