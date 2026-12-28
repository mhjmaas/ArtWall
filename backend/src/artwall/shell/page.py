"""The page of the browser app, which knows the prefix that it is served under, and the
language of Artwall."""

from __future__ import annotations

from pathlib import Path

# The built frontend.
STATIC_DIR = Path(__file__).parent.parent / "static"

# As frontend/index.html has it, for the frontend to read.
_NO_PREFIX = '<meta name="artwall-prefix" content="" />'
# How the build writes the address of a file that belongs to the page.
_BUILT_FILE = '"./'


def page_under(prefix: str, language: str) -> str:
    """Return the page for a prefix, or for "" without one, in a language. The build
    makes one for each language, with what shows before a script runs."""
    page = (STATIC_DIR / f"index.{language}.html").read_text(encoding="utf-8")
    page = page.replace(_NO_PREFIX, _NO_PREFIX.replace('""', f'"{prefix}"'))
    return page.replace(_BUILT_FILE, f'"{prefix}/static/')
