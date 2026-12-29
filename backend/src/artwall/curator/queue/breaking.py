"""Telling a model that does not answer from one thing that it always breaks on, such as
a text that is too long for it. The first is waited for, and the second is a failed try,
or it would hold up all that waits behind it."""

from __future__ import annotations

from collections.abc import Hashable


class Breaking:
    """What the model did not answer about since Artwall started.

    Whatever it did not answer about goes behind the others. So when that has its turn
    again, all others that wait had theirs."""

    def __init__(self) -> None:
        # By what it was about: whether it answered about anything else since.
        self._answered_since: dict[Hashable, bool] = {}
        self._ever_answered = False

    def answered(self, about: Hashable) -> None:
        """Keep that the model answered about something."""
        self._ever_answered = True
        self._answered_since.pop(about, None)
        self._answered_since = dict.fromkeys(self._answered_since, True)

    def no_answer(self, about: Hashable, *, refused: bool) -> bool:
        """Keep that the model did not answer about something, and tell whether that is
        to blame itself. It is when others were answered since the last time, or when
        its server refused it once more, while it did answer others before."""
        before = self._answered_since.get(about)
        if before is None:
            self._answered_since[about] = False
            return False
        return before or (refused and self._ever_answered)
