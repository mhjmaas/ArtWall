"""Test helpers for what is translated of a work right after it was curated."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.curating import details, ended, searching, start
from support.curating_in_dutch import DUTCH_NOTES, matching
from support.scripted_model import Script


def curating(**given: Any) -> Script:
    """The model finds the match, and its own description is not used."""
    return Script([searching("Signac La Rochelle"), matching(**given)])


def curate(client: TestClient, work: str) -> dict[str, Any]:
    start(client, work)
    return ended(client, work)


def is_curated(client: TestClient, work: str) -> bool:
    now = details(client, work)
    return (now["title"], now["curation_status"], now["curators_notes"]) == (
        "La Rochelle",
        "curated",
        DUTCH_NOTES,
    )
