"""What the sources that are on can be asked for a translation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CanAsk:
    """What sources that are on can be asked for the names of a work."""

    pages: tuple[tuple[str, int], ...] = ()
    """The addresses of the pages that matches link to, as GLOB patterns, each with the
    step in which an order asks for them."""
    by_name: int | None = None
    """The step in which an artist is asked for by name, or None when nobody can be."""
    is_known: bool = True
    """Whether it is known which sources are on."""

    @property
    def steps(self) -> set[int]:
        """The steps in which anything can be asked."""
        by_name = () if self.by_name is None else (self.by_name,)
        return {*by_name, *(step for _, step in self.pages)}
