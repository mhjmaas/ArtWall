"""Every sentence that a release could store as a step of the Curator, with the code that
says the same now.

They are from the code of the releases 0.1.0 to 0.5.2, which stored sentences. Never change
one: a catalog can have it.
"""

from __future__ import annotations

from artwall.core.codes import ToldCode, told

DONE: dict[str, ToldCode] = {
    "Looked through the art folders": told("folders-looked-through"),
    "Found no work for “harbour”": told("works-found-for", words="harbour", works=0),
    "Found 1 work for “rochelle”": told("works-found-for", words="rochelle", works=1),
    "Found 2 works": told("works-found", works=2),
    "Read the lists": told("lists-read"),
    "Read the details of “Die Welle”": told("details-read", title="Die Welle"),
    "Read the details of “”": told("untitled-details-read"),
    "Read the details of a work without a title": told("untitled-details-read"),
    "Looked at the picture of “Die Welle”": told(
        "picture-looked-at", title="Die Welle"
    ),
    "Looked at the picture of a work without a title": told("untitled-looked-at"),
    "Looked at the picture of “Die Welle” from Wikidata": told(
        "result-looked-at", source="Wikidata", title="Die Welle"
    ),
    "Looked at the picture of “a result” from The Museum": told(
        "untitled-result-looked-at", source="The Museum"
    ),
    "Searched The Museum for “Die Welle”": told(
        "source-searched", words="Die Welle", source="The Museum"
    ),
    "Recognized the work in a picture from Wikidata": told(
        "work-recognized", source="Wikidata"
    ),
    "Looked through 1 work by Paul Signac in Wikidata": told(
        "artist-looked-through", artist="Paul Signac", source="Wikidata", works=1
    ),
    "Looked through 20 works by Paul Signac in The Museum": told(
        "artist-looked-through", artist="Paul Signac", source="The Museum", works=20
    ),
    "Found no works by Paul Signac in Wikidata": told(
        "artist-without-works", artist="Paul Signac", source="Wikidata"
    ),
    "Found no source that lists works by Paul Signac": told(
        "no-source-lists-artist", artist="Paul Signac"
    ),
    "Compared the picture with 0 others": told("pictures-compared", others=0),
    "Compared the picture with 1 other": told("pictures-compared", others=1),
    "Compared the picture with 12 others, with 30 left": told(
        "pictures-compared-in-part", others=12, left=30
    ),
    "Compared the picture with 12 others, and recognized the work": told(
        "pictures-compared-and-recognized", others=12
    ),
    "Compared the picture with 12 others, and found one that is very close": told(
        "pictures-compared-and-close", others=12
    ),
    "Read about “La Rochelle” in WikiArt": told(
        "read-about", source="WikiArt", title="La Rochelle"
    ),
    "Read about “a result” in Wikipedia": told(
        "read-about-untitled", source="Wikipedia"
    ),
    "Found nothing more about “La Rochelle” in Wikipedia": told(
        "nothing-more-about", title="La Rochelle"
    ),
    "Found nothing more about “a result” in Wikipedia": told(
        "nothing-more-about-untitled"
    ),
    "Looked for a description of “La Rochelle” in WikiArt": told(
        "description-looked-for", title="La Rochelle"
    ),
    "Found no description of “La Rochelle” in WikiArt": told(
        "no-description-found", title="La Rochelle"
    ),
    "Found no other source than WikiArt to search": told(
        "no-other-source", source="WikiArt"
    ),
    "Found no other source than Wikipedia to search": told(
        "no-other-source", source="Wikipedia"
    ),
    "Searched the web for “die welle”": told("web-searched", words="die welle"),
    "Recognized the work in a picture on artvee.com": told(
        "work-recognized-on-web", sites=["artvee.com"]
    ),
    "Recognized the work in pictures on artvee.com and art.salon": told(
        "work-recognized-on-web", sites=["artvee.com", "art.salon"]
    ),
    "Recognized the work in pictures on artvee.com, art.salon and mutualart.com": told(
        "work-recognized-on-web", sites=["artvee.com", "art.salon", "mutualart.com"]
    ),
    "Read a page on artvee.com": told("page-read", site="artvee.com"),
    "Took the title from artvee.com": told(
        "facts-taken", taken=[{"facts": ["title"], "site": "artvee.com"}]
    ),
    "Took the title and artist from artvee.com": told(
        "facts-taken", taken=[{"facts": ["title", "artist"], "site": "artvee.com"}]
    ),
    "Took the title, artist, and year from artvee.com": told(
        "facts-taken",
        taken=[{"facts": ["title", "artist", "year"], "site": "artvee.com"}],
    ),
    "Took the title and artist from artvee.com and the year from art.salon": told(
        "facts-taken",
        taken=[
            {"facts": ["title", "artist"], "site": "artvee.com"},
            {"facts": ["year"], "site": "art.salon"},
        ],
    ),
    "Took the title from artvee.com, the artist from art.salon, and the year from mutualart.com": told(
        "facts-taken",
        taken=[
            {"facts": ["title"], "site": "artvee.com"},
            {"facts": ["artist"], "site": "art.salon"},
            {"facts": ["year"], "site": "mutualart.com"},
        ],
    ),
    "Saved the details of “Die Welle”": told("details-saved", title="Die Welle"),
    "Saved the details of a work without a title": told("untitled-details-saved"),
    "Saved nothing yet: a work without a title waits until WikiArt can be asked again": (
        told("untitled-waits-for-wikiart")
    ),
    "Saved nothing yet: “Die Welle” waits until WikiArt can be asked again": told(
        "work-waits-for-wikiart", title="Die Welle"
    ),
    "Goes on without WikiArt: WikiArt was asked as often as it allows in an hour.": told(
        "goes-on-without-wikiart"
    ),
    "Works without pictures, because “Show it the pictures” is off": told(
        "pictures-switched-off"
    ),
    "Works without pictures, because the model did not pass “It can see pictures”": told(
        "pictures-missed-in-test"
    ),
    "Works without pictures, because the model could not be tested": told(
        "pictures-not-tested"
    ),
}
"""What a task did."""

FAILED: dict[str, ToldCode] = {
    "Asked for something that is not there, and tries another way": told(
        "asked-for-nothing-there"
    ),
    "The details did not pass Artwall’s check, so the Curator corrects them": told(
        "details-not-accepted"
    ),
    "Wanted to ask WikiArt, which comes after the other sources": told(
        "wikiart-too-early"
    ),
    "Wanted to ask Wikipedia, which comes after the other sources": told(
        "wikipedia-too-early"
    ),
    "Wanted to search the web, which comes after the sources": told("web-too-early"),
    "Could not search the sources: No source is switched on.": told(
        "sources-not-searched", why=told("no-source-on")
    ),
    "Could not search the sources: There are no words to look for.": told(
        "sources-not-searched", why=told("no-words")
    ),
    "Could not search WikiArt: WikiArt is switched off.": told(
        "source-not-searched",
        source="WikiArt",
        why=told("source-off-then", source="WikiArt"),
    ),
    "Could not search WikiArt: WikiArt was asked as often as it allows in an hour.": told(
        "source-not-searched", source="WikiArt", why=told("wikiart-spent")
    ),
    "Could not search WikiArt: WikiArt was asked as often as it allows in an hour, so this work waits.": told(
        "source-not-searched", source="WikiArt", why=told("wikiart-spent-and-waits")
    ),
    "Could not search Wikipedia: Wikipedia is switched off.": told(
        "source-not-searched",
        source="Wikipedia",
        why=told("source-off-then", source="Wikipedia"),
    ),
    "Could not search Museum: Modern: The search address did not work: museum.example has nothing there.": told(
        "source-not-searched",
        source="Museum: Modern",
        why=told("address-empty", host="museum.example", address="search"),
    ),
    "Could not search Museum: Modern: The details address did not work:"
    " museum.example took too long to answer.": told(
        "source-not-searched",
        source="Museum: Modern",
        why=told("address-slow", address="details", host="museum.example"),
    ),
    "Could not search Museum: Modern: Museum: Modern took too long to answer.": told(
        "source-not-searched",
        source="Museum: Modern",
        why=told("source-slow", source="Museum: Modern"),
    ),
    "Could not search Wikidata: There was no time left to ask Wikidata.": told(
        "source-not-searched",
        source="Wikidata",
        why=told("no-time-for-source", source="Wikidata"),
    ),
    "Could not list works in Wikidata: Wikidata did not answer as expected. Try again later.": told(
        "works-not-listed",
        source="Wikidata",
        why=told("source-answer-unexpected", source="Wikidata"),
    ),
    "Could not list an artist’s works: No source is switched on.": told(
        "artist-not-listed", why=told("no-source-on")
    ),
    "Could not list an artist’s works: WikiArt is switched off.": told(
        "artist-not-listed", why=told("source-off-then", source="WikiArt")
    ),
    "Could not list an artist’s works: There are no words to look for.": told(
        "artist-not-listed", why=told("no-words")
    ),
    "Could not list an artist’s works: The picture could not be read.": told(
        "artist-not-listed", why=told("picture-not-readable")
    ),
    "Could not look at a picture: The picture could not be read.": told(
        "own-picture-not-looked-at", why=told("picture-not-readable")
    ),
    "Could not look at a found picture: This result has no picture.": told(
        "result-not-looked-at", why=told("result-without-picture")
    ),
    "Could not look at a found picture: The picture could not be read.": told(
        "result-not-looked-at", why=told("picture-not-readable")
    ),
    "Could not look at a found picture: The picture is too large.": told(
        "result-not-looked-at", why=told("result-picture-too-large")
    ),
    "Could not look at a found picture: It took too long.": told(
        "result-not-looked-at", why=told("took-too-long")
    ),
    "Could not compare pictures: The picture could not be read.": told(
        "pictures-not-compared", why=told("picture-not-readable")
    ),
    "Could not read about this work in Wikipedia: Wikipedia is switched off.": told(
        "article-not-read", why=told("source-off-then", source="Wikipedia")
    ),
    "Could not read about this work in Wikipedia: The article address did not work: en.wikipedia.org took too long to answer.": told(
        "article-not-read",
        why=told("address-slow", host="en.wikipedia.org", address="article"),
    ),
    "Could not read about this work in Wikipedia: It took too long.": told(
        "article-not-read", why=told("took-too-long")
    ),
    "Could not look for a description in WikiArt: WikiArt is switched off.": told(
        "description-not-looked-for", why=told("source-off-then", source="WikiArt")
    ),
    "Could not look for a description in WikiArt: This result is from WikiArt itself, so it has its description already.": told(
        "description-not-looked-for", why=told("result-of-wikiart")
    ),
    "Could not look for a description in WikiArt: This result has no title or no artist to find it by.": told(
        "description-not-looked-for", why=told("result-without-names")
    ),
    "Could not look for a description in WikiArt: WikiArt was asked as often as it allows in an hour. Do not wait for it: save the match with the description that you have, or without one.": told(
        "description-not-looked-for", why=told("wikiart-spent-so-save")
    ),
    "Could not look for a description in WikiArt: WikiArt could not be reached. Try again later.": told(
        "description-not-looked-for", why=told("source-unreachable", source="WikiArt")
    ),
    "Could not search the web: Web search was switched off.": told(
        "web-not-searched", why=told("web-search-off")
    ),
    "Could not search the web: There are no words to look for.": told(
        "web-not-searched", why=told("no-words")
    ),
    "Could not search the web: The picture could not be read.": told(
        "web-not-searched", why=told("picture-not-readable")
    ),
    "Could not search the web: There was no time left to wait for an answer.": told(
        "web-not-searched", why=told("no-time-for-web")
    ),
    "Could not search the web: There was no time left to wait for an answer. Go on without the web.": told(
        "web-not-searched", why=told("go-on-without-web", why=told("no-time-for-web"))
    ),
    "Could not search the web: Tavily is busy. Try again later. Go on without the web.": told(
        "web-not-searched",
        why=told("go-on-without-web", why=told("web-service-busy", service="tavily")),
    ),
    "Could not search the web: The search for this work is used up. Go on with what you found.": told(
        "web-not-searched", why=told("work-searches-spent", searches=1)
    ),
    "Could not search the web: The 3 searches for this work are used up. Go on with what you found.": told(
        "web-not-searched", why=told("work-searches-spent", searches=3)
    ),
    "Could not read a page: This is a picture without a page.": told(
        "page-not-read", why=told("picture-without-page")
    ),
    "Could not read a page: This is a picture without a page. Search again for a page that tells about it.": told(
        "page-not-read", why=told("picture-without-page-search-again")
    ),
    "Could not read a page: You read 6 pages in this task, which is all that you can.": told(
        "page-not-read", why=told("enough-pages-read", pages=6)
    ),
    "Could not read a page: You read 6 pages for this work, which is all that you can. Decide with those.": told(
        "page-not-read", why=told("enough-pages-for-work", pages=6)
    ),
    "Could not read a page: Web search was switched off.": told(
        "page-not-read", why=told("web-search-off")
    ),
    "Could not read a page: The picture could not be read.": told(
        "page-not-read", why=told("picture-not-readable")
    ),
    "Could not read a page: artvee.com lets Artwall read nothing.": told(
        "page-not-read", why=told("site-refuses", site="artvee.com")
    ),
    "Could not read a page: artvee.com lets Artwall read nothing. Read another website.": told(
        "page-not-read",
        why=told("read-another-website", why=told("site-refuses", site="artvee.com")),
    ),
    "Could not read a page: artvee.com is busy.": told(
        "page-not-read", why=told("site-busy", site="artvee.com")
    ),
    "Could not read a page: artvee.com is busy. Read another website.": told(
        "page-not-read",
        why=told("read-another-website", why=told("site-busy", site="artvee.com")),
    ),
    "Could not read a page: artvee.com has something else there than a page.": told(
        "page-not-read", why=told("page-is-something-else", site="artvee.com")
    ),
    "Could not read a page: The page address did not work: artvee.com has nothing there. Read another page.": told(
        "page-not-read",
        why=told(
            "read-another-page",
            why=told("address-empty", host="artvee.com", address="page"),
        ),
    ),
}
"""What did not work, with each reason that is the Curator's own."""

SOURCES: dict[str, ToldCode] = {
    "Wikidata is busy. Try again in 1 second.": told(
        "source-busy", source="Wikidata", seconds=1
    ),
    "Wikidata is busy. Try again in 30 seconds.": told(
        "source-busy", source="Wikidata", seconds=30
    ),
    "WikiArt is busy. Try again in 1 minute.": told(
        "source-busy", seconds=60, source="WikiArt"
    ),
    "WikiArt is busy. Try again in 52 minutes.": told(
        "source-busy", seconds=3120, source="WikiArt"
    ),
    "Wikidata took too long to answer.": told("source-slow", source="Wikidata"),
    "The Rijksmuseum did not answer as expected. Try again later.": told(
        "source-answer-unexpected", source="Rijksmuseum"
    ),
    "WikiArt did not answer as expected. Try again later.": told(
        "source-answer-unexpected", source="WikiArt"
    ),
    "WikiArt could not be reached. Try again later.": told(
        "source-unreachable", source="WikiArt"
    ),
    "WikiArt refused to answer. Try again later.": told(
        "source-refuses", source="WikiArt"
    ),
    "WikiArt needs your free keys. Add them under Metadata sources.": told(
        "wikiart-keys-missing"
    ),
    "WikiArt does not accept your keys. Copy them again under Metadata sources.": told(
        "wikiart-keys-refused"
    ),
    "The address has a place for an API key. Enter one.": told("key-place-empty"),
    "The API key did not work: museum.example did not accept it.": told(
        "key-refused", host="museum.example"
    ),
    "museum.example refused the search. It may need an API key.": told(
        "key-may-be-needed", host="museum.example", address="search"
    ),
    "The search address did not work: it is not a valid address.": told(
        "address-invalid", address="search"
    ),
    "The search address did not work: museum.example refused to answer.": told(
        "address-refuses", host="museum.example", address="search"
    ),
    "The search address did not work: museum.example has nothing there.": told(
        "address-empty", host="museum.example", address="search"
    ),
    "The search address did not work: museum.example answered with error 500.": told(
        "address-error", host="museum.example", address="search", status=500
    ),
    "The details address did not work: museum.example took too long to answer.": told(
        "address-slow", host="museum.example", address="details"
    ),
    "The sign-in address did not work: www.wikiart.org could not be reached.": told(
        "address-unreachable", host="www.wikiart.org", address="sign-in"
    ),
    "The list address did not work: museum.example did not answer with JSON.": told(
        "address-not-json", host="museum.example", address="list"
    ),
    "The picture address did not work: museum.example sent too much at once.": told(
        "address-too-much", host="museum.example", address="picture"
    ),
    "The search address did not work: museum.example sent a compressed answer, which was not asked for.": told(
        "address-compressed", host="museum.example", address="search"
    ),
    "The search address did not work: museum.example sent a compressed answer that is damaged.": told(
        "address-damaged", host="museum.example", address="search"
    ),
    "The search address did not work: museum.example leads to something that is not a web address.": told(
        "address-leads-nowhere", host="museum.example", address="search"
    ),
    "The search address did not work: museum.example wants to send the API key on to another server.": told(
        "address-sends-key-on", host="museum.example", address="search"
    ),
    "The search address did not work: museum.example redirects too many times.": told(
        "address-redirects", host="museum.example", address="search"
    ),
    "The page address did not work: museum.example is not at a usual address of a website.": told(
        "address-not-usual", host="museum.example", address="page"
    ),
    "The page address did not work: museum.example leads to an address that is not public.": told(
        "address-not-public", host="museum.example", address="page"
    ),
    "The details address did not work: it does not lead to a result.": told(
        "details-not-there"
    ),
    "The result list did not work: there is no list at “data.items”. It has: info, config.": told(
        "results-not-there", path="data.items", names=["info", "config"]
    ),
    "The result list did not work: there is no list at “data.items”. ": told(
        "results-not-there", path="data.items", names=[]
    ),
    "The result list did not work: there is no list in the answer itself. It has: info.": told(
        "results-not-itself", names=["info"]
    ),
    "The result list did not work: the results at “data” have no ID for the details address.": told(
        "results-without-id", path="data"
    ),
    "The result list did not work: the results at “data” are not complete. If they are IDs, enter a details address.": told(
        "results-not-complete", path="data"
    ),
    "The fields did not work: no result has a title at “name”. It has: id, title.": told(
        "title-not-there", field="name", names=["id", "title"]
    ),
}
"""Why a source did not answer, which follows on a colon."""

WEB: dict[str, ToldCode] = {
    "Web search needs a key or an address first.": told("web-search-not-set-up"),
    "The settings in web_search.json could not be read.": told(
        "web-search-unreadable", file="web_search.json"
    ),
    "The web searches for this month are used up.": told("web-searches-spent"),
    "Tavily does not accept this key.": told("tavily-key-refused"),
    "Tavily says that its credits are used up.": told("tavily-credits-spent"),
    "Tavily could not be reached. Try again later.": told("tavily-has-problem"),
    "Tavily did not answer as expected. Try again later.": told(
        "source-answer-unexpected", source="Tavily"
    ),
    "Tavily took too long to answer.": told("web-service-slow", service="tavily"),
    "Tavily could not be reached.": told("web-service-unreachable", service="tavily"),
    "SearXNG answers, but not in a form Artwall can read.": told("searxng-not-json"),
    "Nothing answers at the address of your SearXNG.": told("searxng-not-there"),
    "Your SearXNG has a problem now. Try again later.": told("searxng-has-problem"),
    "The search engines that your SearXNG asks did not answer. Try again later.": told(
        "search-engines-silent"
    ),
    "Your SearXNG is busy. Try again later.": told(
        "web-service-busy", service="searxng"
    ),
    "Your SearXNG took too long to answer.": told(
        "web-service-slow", service="searxng"
    ),
    "Your SearXNG could not be reached.": told(
        "web-service-unreachable", service="searxng"
    ),
}
"""Why the web could not be searched, in the same way."""
