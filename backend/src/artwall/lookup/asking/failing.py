"""What went wrong with an address of a source: for the user as a code, and for the log
and the Curator's model in English."""

from __future__ import annotations

from artwall.core.codes import ToldCode, told
from artwall.lookup.asking.answer_body import RefusedAnswerError
from artwall.lookup.exceptions import SourceError, SourceRefusesError

TEMPORARY_STATUSES = (408, *range(500, 600))
"""What a source answers when the fault is its own, or when it took too long."""


def failed(
    label: str, code: ToldCode, reason: str, *, temporary: bool = False
) -> SourceError:
    """Tell that an address did not work. The label names it, as in "search"."""
    message = f"The {label} address did not work: {reason}"
    return SourceError("address", code, message, temporary=temporary)


def refused_answer(label: str, host: str, error: RefusedAnswerError) -> SourceError:
    """Tell that Artwall did not take what an address answered."""
    return failed(label, _told_of(error, label, host), f"{host} {error}")


def refused_request(
    label: str, host: str, status: int, *, takes_key: bool, has_key: bool
) -> SourceError:
    """Tell what it means that an address answered with another status than that all is
    well. Without a server that takes the key, a refusal says nothing about the key."""
    if status in (401, 403) and not takes_key:
        return SourceRefusesError(
            "address",
            told("address-refuses", address=label, host=host),
            f"The {label} address did not work: {host} refused to answer.",
        )
    if status in (401, 403) and has_key:
        return SourceError(
            "key",
            told("key-refused", host=host),
            f"The API key did not work: {host} did not accept it.",
        )
    if status in (401, 403):
        return SourceError(
            "key",
            told("key-may-be-needed", address=label, host=host),
            f"{host} refused the {label}. It may need an API key.",
        )
    if status in (404, 410):
        code = told("address-empty", address=label, host=host)
        return failed(label, code, f"{host} has nothing there.")
    return failed(
        label,
        told("address-error", address=label, host=host, status=status),
        f"{host} answered with error {status}.",
        temporary=status in TEMPORARY_STATUSES,
    )


def _told_of(error: RefusedAnswerError, address: str, host: str) -> ToldCode:
    match error.fault:
        case "too-much":
            return told("address-too-much", address=address, host=host)
        case "compressed":
            return told("address-compressed", address=address, host=host)
        case "damaged":
            return told("address-damaged", address=address, host=host)
        case "leads-nowhere":
            return told("address-leads-nowhere", address=address, host=host)
        case "sends-key-on":
            return told("address-sends-key-on", address=address, host=host)
        case "redirects":
            return told("address-redirects", address=address, host=host)
        case "not-usual":
            return told("address-not-usual", address=address, host=host)
        case "not-public":
            return told("address-not-public", address=address, host=host)
