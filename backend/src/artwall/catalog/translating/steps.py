"""How far a work or a name is in the queues for translations."""

from __future__ import annotations

CURATORS_STEP = 10
"""The step of a work that waits for the Curator, after all that ask the sources."""
DONE_STEP = 20
"""That of a work which waits for nothing more, as long as its order runs: the order
counts it, and never twice when it is asked for again."""
MOST_TRIES = 3
NAME_WAITS = f"NOT is_done AND tries < {MOST_TRIES}"
"""Which rows of names_to_translate wait still, busy ones too, as SQL."""
