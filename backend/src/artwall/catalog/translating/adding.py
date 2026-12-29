"""Having works that lack something in a language wait in the queue as part of an order,
in SQL that runs in the caller's transaction."""

from __future__ import annotations

import sqlite3

from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.lacking import (
    FOUND,
    ONLY,
    Among,
    found_values,
    found_values_among,
)
from artwall.catalog.translating.steps import DONE_STEP

_GOES_THERE = f"step = {DONE_STEP} OR place > excluded.place"
JOINS_ORDER = f"""in_order = 1, by_curator = max(by_curator, excluded.by_curator),
    place = iif({_GOES_THERE}, excluded.place, place),
    added = iif({_GOES_THERE}, excluded.added, added),
    tries = iif(step = {DONE_STEP}, 0, tries),
    put_off = iif(step = {DONE_STEP}, 0, put_off),
    step = iif(step = {DONE_STEP}, excluded.step, step)"""
"""What changes of a work in the queue that joins an order. It keeps its place and its
step, unless it waited by itself behind all others, or was done in the same order."""


def add_lacking_to_queue(
    connection: sqlite3.Connection,
    language: str,
    can_ask: CanAsk,
    among: Among | None,
    *,
    place: int,
    added: int,
    step_without_source: int,
    by_curator: bool,
) -> None:
    """Have the works that lack something wait in the queue as part of the order for
    their language, each for the first step in which a source can be asked for it. The
    others go to another step."""
    only = "" if among is None else ONLY
    values = (
        found_values(connection, language, can_ask)
        if among is None
        else found_values_among(connection, language, can_ask, among)
    )
    connection.execute(
        f"""INSERT INTO translation_queue
            (work, language, place, added, step, by_curator, in_order)
        {FOUND.format(only=only)}
        SELECT number, :language, :place, :added, coalesce(step, :other_step),
            :by_curator, 1
        FROM lacking LEFT JOIN (
            SELECT number AS asked, min(step) AS step FROM to_ask GROUP BY number
        ) ON asked = number
        WHERE true
        ON CONFLICT (work, language) DO UPDATE SET {JOINS_ORDER}""",
        {
            **values,
            "place": place,
            "added": added,
            "other_step": step_without_source,
            "by_curator": by_curator,
        },
    )
