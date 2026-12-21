"""What can go wrong with a Frame, in words for the user, and for the log."""

from __future__ import annotations

import re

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
    return FrameProblem(
        "nothing",
        "Nothing answers at this address",
        "Check it, and whether the TV is on.",
    )


def not_a_frame() -> FrameProblem:
    """A TV answers that shows no art."""
    return FrameProblem(
        "not-frame",
        "This TV is not a Frame",
        "Artwall can only send art to a Samsung The Frame.",
    )


def already_there(name: str) -> FrameProblem:
    """The TV is connected already."""
    return FrameProblem("twice", "You already have this TV", f"It is your {name}.")


def asleep() -> FrameProblem:
    """The TV answers from its standby, and could not be woken."""
    return FrameProblem(
        "asleep",
        "This Frame is asleep",
        "Turn it on with the remote, and try again.",
    )


def silent() -> FrameProblem:
    """A connected Frame does not answer while something is sent to it."""
    return FrameProblem(
        "silent", "This Frame does not answer", "Is it on? Your mat is kept."
    )


def other_tv(name: str) -> FrameProblem:
    """Another TV has the address now, which must not get what is sent."""
    return FrameProblem(
        "other-tv",
        "Another TV answers at this address",
        f"Your {name} may have a new one. Look it up on the TV.",
    )


def not_shown() -> FrameProblem:
    """The TV has the picture, and does not say that it shows it."""
    return FrameProblem(
        "not-shown",
        "This Frame does not show the work",
        "It has the picture, but shows something else. Try again.",
    )


def unreadable() -> FrameProblem:
    """The original cannot be read."""
    return FrameProblem(
        "unreadable",
        "This picture could not be read",
        "Is the drive with your art connected?",
    )


def while_pairing(error: FrameError) -> FrameProblem:
    """Tell why the TV was not connected."""
    if isinstance(error, Unauthorized):
        return FrameProblem(
            "denied",
            "The TV did not allow Artwall",
            "Ask again, and choose Allow. If the TV no longer asks, look in its "
            "settings for the devices that may connect, and allow Artwall there.",
        )
    if isinstance(error, Timeout):
        return FrameProblem(
            "unanswered",
            "The question on the TV got no answer",
            "Ask again, and choose Allow with the remote.",
        )
    if isinstance(error, Unreachable):
        return nothing_there()
    return FrameProblem(
        "no-art-mode",
        "This Frame does not let Artwall send art",
        "Turn the TV off and on, and try again.",
    )


def not_deleted() -> FrameProblem:
    """The TV lists works that it was to delete."""
    return FrameProblem(
        "not-deleted",
        "This Frame did not delete all the works",
        "Try again, or remove it and keep the works.",
    )


def while_sending(error: FrameError) -> FrameProblem:
    """Tell why a work was not sent or shown."""
    if asks_again(error):
        return FrameProblem(
            "forgotten",
            "This Frame does not accept Artwall any more",
            "Connect it again, and choose Allow on the TV.",
        )
    if isinstance(error, Unreachable):
        return silent()
    if isinstance(error, TVRefused):
        return FrameProblem(
            "refused",
            "This Frame refused the work",
            "Try again, or turn the TV off and on first.",
        )
    return FrameProblem(
        "slow",
        "This Frame took too long",
        "It may still be busy. Try again in a moment.",
    )
