"""The structure of the catalog database: its version, and creating or upgrading it."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from artwall.catalog.lists.starters import add_starter_entries
from artwall.catalog.tables import TABLES
from artwall.catalog.upgrades.steps import (
    OLDEST_STRUCTURE,
    refuse_newer,
    refuse_unsupported,
    upgrade_catalog,
)
from artwall.core.database import connect_database

# Goes up with every change to the tables, or to what their values mean. From the first
# release on, each change needs a step in upgrades/steps.py and a recorded catalog.
STRUCTURE_VERSION = 20


def create_tables(connection: sqlite3.Connection, first: str = "") -> None:
    """Create the tables with the starter lists, after other SQL when that is given.

    All of it is one transaction, which the caller commits."""
    connection.executescript(
        f"BEGIN IMMEDIATE; {first} {TABLES}"
        f" PRAGMA application_id = {STRUCTURE_VERSION};"
    )
    add_starter_entries(connection)


def initialize_database(data_dir: Path, db_path: Path) -> None:
    """Create the tables of a new catalog, or upgrade the one that exists.

    Raises CatalogStructureError and CatalogUpgradeError."""
    with connect_database(data_dir, db_path) as connection:
        # In this order, because another thread may be creating the tables.
        exists = connection.execute("SELECT 1 FROM sqlite_master").fetchone()
        # The application ID holds it, because the snapshot number has user_version.
        structure = connection.execute("PRAGMA application_id").fetchone()[0]
        if not exists:
            create_tables(connection)
            return
    if structure > STRUCTURE_VERSION:
        raise refuse_newer(data_dir)
    if structure < OLDEST_STRUCTURE:
        raise refuse_unsupported(data_dir)
    if structure < STRUCTURE_VERSION:
        upgrade_catalog(data_dir, db_path, STRUCTURE_VERSION)
