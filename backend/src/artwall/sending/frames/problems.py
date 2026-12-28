"""What can go wrong with a Frame, for the user and for the log."""

from __future__ import annotations

import re

from artwall.core.codes import told
from artwall.sending.frames.exceptions import FrameProblem
from artwall.sending.samsung.protocol import (
    FrameError,
    Timeout,
    TVRefused,
    Unauthorized,
    Unreachable,
)

_TOKEN = re.compile(r"token=[^&\s'\"]*")
# What the copied TV code was waiting for when the TV asks the user, and nobody answers.
_ASKING = (
    "connection accepted on the TV",
    "the request on the TV screen was not answered",
)


def for_log(words: object) -> str:
    """Return words without the token, which some errors have in an address."""
    return _TOKEN.sub("token=…", str(words))


def asks_again(error: FrameError) -> bool:
    """Tell whether the TV does not accept Artwall any more: it refuses, or it asks the
    user again and got no answer."""
    return isinstance(error, Unauthorized) or (
        isinstance(error, Timeout) and error.what in _ASKING
    )


def nothing_there() -> FrameProblem:
    """No TV answers at an address that the user entered."""
    return FrameProblem(told("nothing-at-address"), "Nothing answers at this address")


def not_a_frame() -> FrameProblem:
    """A TV answers that shows no art."""
    return FrameProblem(told("tv-is-no-frame"), "This TV is not a Frame")


def already_there(name: str) -> FrameProblem:
    """The TV is connected already."""
    return FrameProblem(
        told("tv-connected-already", frame=name), "You already have this TV"
    )


def asleep() -> FrameProblem:
    """The TV answers from its standby, and could not be woken."""
    return FrameProblem(told("frame-asleep"), "This Frame is asleep")


def silent() -> FrameProblem:
    """A connected Frame does not answer while something is sent to it."""
    return FrameProblem(told("frame-silent"), "This Frame does not answer")


def other_tv(name: str) -> FrameProblem:
    """Another TV has the address now, which must not get what is sent."""
    return FrameProblem(
        told("other-tv-at-address", frame=name), "Another TV answers at this address"
    )


def not_shown() -> FrameProblem:
    """The TV has the picture, and does not say that it shows it."""
    return FrameProblem(told("work-not-shown"), "This Frame does not show the work")


def unreadable() -> FrameProblem:
    """The original cannot be read."""
    return FrameProblem(told("work-unreadable"), "This picture could not be read")


def while_pairing(error: FrameError) -> FrameProblem:
    """Tell why the TV was not connected."""
    if isinstance(error, Unauthorized):
        return FrameProblem(told("connecting-denied"), "The TV did not allow Artwall")
    if isinstance(error, Timeout):
        return FrameProblem(
            told("connecting-unanswered"), "The question on the TV got no answer"
        )
    if isinstance(error, Unreachable):
        return nothing_there()
    return FrameProblem(
        told("frame-refuses-art"), "This Frame does not let Artwall send art"
    )


def not_deleted() -> FrameProblem:
    """The TV lists works that it was to delete."""
    return FrameProblem(
        told("works-not-deleted"), "This Frame did not delete all the works"
    )


def while_sending(error: FrameError) -> FrameProblem:
    """Tell why a work was not sent or shown."""
    if asks_again(error):
        return FrameProblem(
            told("frame-forgot-artwall"), "This Frame does not accept Artwall any more"
        )
    if isinstance(error, Unreachable):
        return silent()
    if isinstance(error, TVRefused):
        return FrameProblem(told("frame-refused-work"), "This Frame refused the work")
    return FrameProblem(told("frame-too-slow"), "This Frame took too long")
