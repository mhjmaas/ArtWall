"""The exception types of searching the web. Their messages are for the user."""

from __future__ import annotations

from datetime import date


class WebSearchError(Exception):
    """The web could not be searched."""


class SwitchedOffError(WebSearchError):
    """Web search is off."""

    def __init__(self) -> None:
        super().__init__("Web search was switched off.")


class NotConnectedError(WebSearchError):
    """There is no key or address that works yet."""

    def __init__(self) -> None:
        super().__init__("Web search needs a key or an address first.")


class UnreadableWebSearchError(WebSearchError):
    """The file with the settings cannot be read. It is left as it is, because it may
    have a key."""


class MonthSpentError(WebSearchError):
    """This month's searches are used up."""

    def __init__(self, starts_again: date) -> None:
        super().__init__("The web searches for this month are used up.")
        self.starts_again = starts_again


class ServiceError(WebSearchError):
    """The service gave no answer that can be used."""


class KeyRefusedError(ServiceError):
    """Tavily does not accept the key."""

    def __init__(self) -> None:
        super().__init__("Tavily does not accept this key.")


class NotJsonError(ServiceError):
    """Something answers, but not as SearXNG does with JSON switched on."""

    def __init__(self) -> None:
        super().__init__("SearXNG answers, but not in a form Artwall can read.")


class NothingThereError(ServiceError):
    """Nothing answers at the address."""

    def __init__(self) -> None:
        super().__init__("Nothing answers at the address of your SearXNG.")


class NotNowError(ServiceError):
    """The service cannot be used for now."""


class CreditsSpentError(ServiceError):
    """Tavily says that its credits are used up."""

    def __init__(self) -> None:
        super().__init__("Tavily says that its credits are used up.")
