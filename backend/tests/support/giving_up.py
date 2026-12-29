"""Test helpers for a Curator that says "no clear match"."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from artwall.curator.model.store import ModelStore


def refused_for_the_picture(answer: dict[str, Any]) -> bool:
    """Tell whether a save was refused because Artwall recognized the work."""
    refused = "Artwall recognized the user's work" in answer.get("problem", "")
    assert refused is not ("saved" in answer)
    return refused


def without_pictures(model: ModelStore) -> None:
    """Switch "Show it the pictures" off."""
    model.change(
        lambda one: replace(
            one, connection=replace(one.connection, show_pictures=False)
        )
    )
