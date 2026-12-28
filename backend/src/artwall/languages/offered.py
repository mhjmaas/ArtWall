"""The languages that Artwall is offered in."""

from __future__ import annotations

from collections.abc import Mapping

ENGLISH = "en"
"""What Artwall speaks until somebody chooses, and what the others are translated from."""

OFFERED: Mapping[str, str] = {ENGLISH: "English", "nl": "Nederlands"}
"""Each language by its code, with its own name for itself. One is only added with all that
docs/languages/README.md lists, and never taken away again."""

NOT_KNOWN = "und"
"""Stands for the language of a text when nobody told it, such as that of a name from a
file. ISO 639 has this code for a language that is not determined."""
