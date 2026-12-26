"""Telling whether the only picture there is was added in Artwall."""

from __future__ import annotations

import posixpath
from collections.abc import Iterable

from artwall.catalog.store import Catalog


def added_to(catalog: Catalog, added: Iterable[str]) -> str | None:
    """Return the folder of the only picture when it is one of these that were added in
    Artwall. It is empty for the art root. None when the picture was copied into the art
    root, and when there are others or none."""
    commit = catalog.last_commit()
    if commit is None or commit.count != 1:
        return None
    found = (catalog.find(work) for work in added)
    folders = (posixpath.dirname(one.relative_path) for one in found if one)
    return next(folders, None)
