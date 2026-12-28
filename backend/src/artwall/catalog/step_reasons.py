"""Why something did not work, as the steps of a release told it: the errors of sources and
of web search, and what the Curator's tools could not do. No sentence here ever changes,
because catalogs have them."""

from __future__ import annotations

from artwall.core.known_sentences import Known, KnownSentences


def _wrong_address(why: str) -> str:
    """Return the pattern for what is wrong with one address of a source."""
    return rf"The (?P<address>[\w-]+) address did not work: {why}"


_HOST = r"(?P<host>\S*)"
_SPENT = r"WikiArt was asked as often as it allows in an hour"
_NAMES = r"(?: It has: (?P<names>.*)\.| )?"

_SOURCES = [
    Known(
        "wikiart-keys-missing",
        r"WikiArt needs your free keys\. Add them under"
        r" Metadata sources\.",
    ),
    Known(
        "wikiart-keys-refused",
        r"WikiArt does not accept your keys\. Copy them again"
        r" under Metadata sources\.",
    ),
    Known("key-place-empty", r"The address has a place for an API key\. Enter one\."),
    Known("key-refused", rf"The API key did not work: {_HOST} did not accept it\."),
    Known(
        "key-may-be-needed",
        rf"{_HOST} refused the (?P<address>[\w-]+)\. It may need"
        r" an API key\.",
    ),
    Known(
        "details-not-there",
        r"The details address did not work: it does not lead to a"
        r" result\.",
    ),
    Known("address-invalid", _wrong_address(r"it is not a valid address\.")),
    Known("address-refuses", _wrong_address(rf"{_HOST} refused to answer\.")),
    Known("address-empty", _wrong_address(rf"{_HOST} has nothing there\.")),
    Known(
        "address-error",
        _wrong_address(
            rf"{_HOST} answered with error"
            r" (?P<status>\d+)\."
        ),
    ),
    Known("address-slow", _wrong_address(rf"{_HOST} took too long to answer\.")),
    Known("address-unreachable", _wrong_address(rf"{_HOST} could not be reached\.")),
    Known("address-not-json", _wrong_address(rf"{_HOST} did not answer with JSON\.")),
    Known("address-too-much", _wrong_address(rf"{_HOST} sent too much at once\.")),
    Known(
        "address-compressed",
        _wrong_address(
            rf"{_HOST} sent a compressed answer,"
            r" which was not asked for\."
        ),
    ),
    Known(
        "address-damaged",
        _wrong_address(
            rf"{_HOST} sent a compressed answer that is"
            r" damaged\."
        ),
    ),
    Known(
        "address-leads-nowhere",
        _wrong_address(
            rf"{_HOST} leads to something that is"
            r" not a web address\."
        ),
    ),
    Known(
        "address-sends-key-on",
        _wrong_address(
            rf"{_HOST} wants to send the API key on"
            r" to another server\."
        ),
    ),
    Known("address-redirects", _wrong_address(rf"{_HOST} redirects too many times\.")),
    Known(
        "address-not-usual",
        _wrong_address(
            rf"{_HOST} is not at a usual address of a"
            r" website\."
        ),
    ),
    Known(
        "address-not-public",
        _wrong_address(
            rf"{_HOST} leads to an address that is"
            r" not public\."
        ),
    ),
    Known(
        "results-not-there",
        r"The result list did not work: there is no list at"
        rf" “(?P<path>.*?)”\.{_NAMES}",
    ),
    Known(
        "results-not-itself",
        r"The result list did not work: there is no list in the"
        rf" answer itself\.{_NAMES}",
    ),
    Known(
        "results-without-id",
        r"The result list did not work: the results at"
        r" “(?P<path>.*)” have no ID for the details address\.",
    ),
    Known(
        "results-not-complete",
        r"The result list did not work: the results at"
        r" “(?P<path>.*)” are not complete\. If they are IDs, enter a details"
        r" address\.",
    ),
    Known(
        "title-not-there",
        r"The fields did not work: no result has a title at"
        rf" “(?P<field>.*?)”\.{_NAMES}",
    ),
]

_WEB = [
    Known("web-search-off", r"Web search was switched off\."),
    Known("web-search-not-set-up", r"Web search needs a key or an address first\."),
    Known(
        "web-search-unreadable", r"The settings in (?P<file>\S+) could not be read\."
    ),
    Known("web-searches-spent", r"The web searches for this month are used up\."),
    Known("tavily-key-refused", r"Tavily does not accept this key\."),
    Known("tavily-credits-spent", r"Tavily says that its credits are used up\."),
    Known("tavily-has-problem", r"Tavily could not be reached\. Try again later\."),
    Known("searxng-not-json", r"SearXNG answers, but not in a form Artwall can read\."),
    Known("searxng-not-there", r"Nothing answers at the address of your SearXNG\."),
    Known("searxng-has-problem", r"Your SearXNG has a problem now\. Try again later\."),
    Known(
        "search-engines-silent",
        r"The search engines that your SearXNG asks did not"
        r" answer\. Try again later\.",
    ),
    *(
        Known(code, rf"{name} {what}", {"service": service})
        for service, name in (("tavily", "Tavily"), ("searxng", "Your SearXNG"))
        for code, what in (
            ("web-service-busy", r"is busy\. Try again later\."),
            ("web-service-slow", r"took too long to answer\."),
            ("web-service-unreachable", r"could not be reached\."),
        )
    ),
    Known(
        "page-is-something-else",
        r"(?P<site>\S+) has something else there than a"
        r" page\.",
    ),
]

_TOOLS = [
    Known("picture-not-readable", r"The picture could not be read\."),
    Known("result-picture-too-large", r"The picture is too large\."),
    Known("result-without-picture", r"This result has no picture\."),
    Known("took-too-long", r"It took too long\."),
    Known("no-source-on", r"No source is switched on\."),
    Known("no-words", r"There are no words to look for\."),
    Known("wikiart-spent", rf"{_SPENT}\."),
    Known("no-time-for-source", r"There was no time left to ask (?P<source>.+)\."),
    Known("no-time-for-web", r"There was no time left to wait for an answer\."),
    Known(
        "work-searches-spent",
        r"The search for this work is used up\. Go on with what"
        r" you found\.",
        {"searches": 1},
    ),
    Known(
        "work-searches-spent",
        r"The (?P<searches>\d+) searches for this work are used"
        r" up\. Go on with what you found\.",
    ),
    Known("picture-without-page", r"This is a picture without a page\."),
    Known(
        "enough-pages-read",
        r"You read (?P<pages>\d+) pages in this task, which is all"
        r" that you can\.",
    ),
    Known("site-refuses", r"(?P<site>\S+) lets Artwall read nothing\."),
    Known("site-busy", r"(?P<site>\S+) is busy\."),
]

_UNTIL_0_3_1 = [
    Known("source-off-then", r"(?P<source>WikiArt|Wikipedia) is switched off\."),
    Known(
        "result-of-wikiart",
        r"This result is from WikiArt itself, so it has its"
        r" description already\.",
    ),
    Known(
        "result-without-names",
        r"This result has no title or no artist to find it"
        r" by\.",
    ),
    Known("wikiart-spent-and-waits", rf"{_SPENT}, so this work waits\."),
    Known(
        "wikiart-spent-so-save",
        rf"{_SPENT}\. Do not wait for it: save the match with"
        r" the description that you have, or without one\.",
    ),
    Known(
        "picture-without-page-search-again",
        r"This is a picture without a page\."
        r" Search again for a page that tells about it\.",
    ),
    Known(
        "enough-pages-for-work",
        r"You read (?P<pages>\d+) pages for this work, which"
        r" is all that you can\. Decide with those\.",
    ),
    # These went on with what the model was to do.
    Known("go-on-without-web", r"(?P<why>.+) Go on without the web\."),
    Known("read-another-page", r"(?P<why>.+) Read another page\."),
    Known("read-another-website", r"(?P<why>.+) Read another website\."),
]

# Last, because the name of a source can be anything.
_ANY_SOURCE = [
    Known(
        "source-busy",
        r"(?P<source>.+) is busy\. Try again in"
        r" (?:(?P<seconds>\d+) seconds?|(?P<minutes>\d+) minutes?)\.",
        any_name=True,
    ),
    Known(
        "source-refuses",
        r"(?P<source>.+) refused to answer\. Try again later\.",
        any_name=True,
    ),
    Known(
        "source-unreachable",
        r"(?P<source>.+) could not be reached\. Try again"
        r" later\.",
        any_name=True,
    ),
    # Only the Rijksmuseum has an article there.
    Known(
        "source-answer-unexpected",
        r"(?:The (?=Rijksmuseum ))?(?P<source>.+) did not"
        r" answer as expected\. Try again later\.",
        any_name=True,
    ),
    Known("source-slow", r"(?P<source>.+) took too long to answer\.", any_name=True),
]

REASONS = KnownSentences([*_SOURCES, *_WEB, *_TOOLS, *_UNTIL_0_3_1, *_ANY_SOURCE])
