"""The exception types of searching the web. Their reasons are for the user, and their
messages say the same in English to the log and the Curator's model."""

from __future__ import annotations

from datetime import date

from artwall.core.codes import ToldError, told


class WebSearchError(ToldError):
    """The web could not be searched."""


class SwitchedOffError(WebSearchError):
    """Web search is off."""

    def __init__(self) -> None:
        super().__init__(told("web-search-off"), "Web search was switched off.")


class NotConnectedError(WebSearchError):
    """There is no key or address that works yet."""

    def __init__(self) -> None:
        super().__init__(
            told("web-search-not-set-up"),
            "Web search needs a key or an address first.",
        )


class UnreadableWebSearchError(WebSearchError):
    """The file with the settings cannot be read. It is left as it is, because it may
    have a key."""


class MonthSpentError(WebSearchError):
    """This month's searches are used up."""

    def __init__(self, starts_again: date) -> None:
        super().__init__(
            told("web-searches-spent"), "The web searches for this month are used up."
        )
        self.starts_again = starts_again


class ServiceError(WebSearchError):
    """The service gave no answer that can be used."""


class KeyRefusedError(ServiceError):
    """Tavily does not accept the key."""

    def __init__(self) -> None:
        super().__init__(told("tavily-key-refused"), "Tavily does not accept this key.")


class NotJsonError(ServiceError):
    """Something answers, but not as SearXNG does with JSON switched on."""

    def __init__(self) -> None:
        super().__init__(
            told("searxng-not-json"),
            "SearXNG answers, but not in a form Artwall can read.",
        )


class NothingThereError(ServiceError):
    """Nothing answers at the address."""

    def __init__(self) -> None:
        super().__init__(
            told("searxng-not-there"),
            "Nothing answers at the address of your SearXNG.",
        )


class NotNowError(ServiceError):
    """The service cannot be used for now."""


class CreditsSpentError(ServiceError):
    """Tavily says that its credits are used up."""

    def __init__(self) -> None:
        super().__init__(
            told("tavily-credits-spent"), "Tavily says that its credits are used up."
        )
