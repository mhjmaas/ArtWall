# Wikipedia links and APIs for artwork metadata

## Findings

Wikidata artwork items can have both language-specific `descriptions` and Wikipedia `sitelinks`. I checked the three artwork items discussed earlier with the official Wikidata `wbgetentities` API, requesting `props=sitelinks|descriptions` and the English, German, French, and Dutch sitelinks:

| Wikidata item | English Wikipedia sitelink | Other checked sitelinks |
| --- | --- | --- |
| [Q45585 — The Starry Night](https://www.wikidata.org/wiki/Q45585) | `The Starry Night` | `Sternennacht`, `La Nuit étoilée (1889)`, `De sterrennacht` |
| [Q1218349 — Yellow Cow](https://www.wikidata.org/wiki/Q1218349) | `Yellow Cow` | `Die gelbe Kuh`, `La Vache jaune` |
| [Q219831 — The Night Watch](https://www.wikidata.org/wiki/Q219831) | `The Night Watch` | `Die Nachtwache`, `La Ronde de nuit`, `De Nachtwacht` |

So all three have an English Wikipedia page. Wikidata descriptions are not necessarily long artwork essays: for example, the English description of Q45585 is “painting by Vincent van Gogh”, although other languages can contain longer text.

The official API documentation confirms that `wbgetentities` supports both `descriptions` and `sitelinks`: <https://www.wikidata.org/w/api.php?action=help&modules=wbgetentities>. Wikidata sitelinks are links to pages on other Wikimedia sites: <https://www.wikidata.org/wiki/Help:Sitelinks>.

## Wikipedia APIs that exist

### Action API

The public [MediaWiki Action API](https://www.mediawiki.org/wiki/API:Action_API) supports full-text search and page details. In particular, a generator search can combine search and details in one request:

```text
action=query
 generator=search
 gsrsearch={query}
 gsrnamespace=0
 prop=extracts|pageimages|info|pageprops
 explaintext=1
 exintro=1
 inprop=url
 piprop=thumbnail|original
 pithumbsize=1200
 format=json
 formatversion=2
```

I tested this against English Wikipedia. The response's `query.pages` list contains, when available:

- `title` and `fullurl`;
- a plain-text `extract`;
- `thumbnail.source` and `original.source`;
- `pageprops.wikibase_item` and `pageprops.wikibase-shortdesc`.

For example, the generator search for “The Starry Night” returned Q45585 and its Wikipedia extract and image. It also returned other results, including a song, so search results are not artwork matches by themselves. The official search documentation is at <https://www.mediawiki.org/wiki/API:Search>, and the TextExtracts documentation is at <https://www.mediawiki.org/wiki/Extension:TextExtracts>.

### REST page summary

The public REST summary endpoint also exists:

```text
https://en.wikipedia.org/api/rest_v1/page/summary/{title}
```

I tested it for `The_Starry_Night`, `Yellow_Cow`, and `The_Night_Watch`. Each response included the Wikipedia title, `wikibase_item`, a short `description`, a prose `extract`, image URLs, and `content_urls` for the article. For example, <https://en.wikipedia.org/api/rest_v1/page/summary/The_Starry_Night> returned `wikibase_item: Q45585` and an extract beginning “The Starry Night is an oil-on-canvas painting…”.

The Wikimedia REST API overview is at <https://www.mediawiki.org/wiki/Wikimedia_REST_API>.

These read endpoints did not require an API key in my checks. Wikimedia still applies rate limits and asks for a meaningful User-Agent with contact information; see <https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits>. Artwall already has Wikimedia request pooling and contact/header handling in `backend/src/artwall/lookup/etiquette.py` and `courtesy.py`.

## What this means for Artwall

### A basic custom source is already possible

I validated a `SourceInput` using the Action API generator search with:

```text
results_path = query.pages
fields.title = title
fields.description = extract
fields.picture = thumbnail.source
fields.link = fullurl
```

I also passed a live response through Artwall's existing `listed_results()` and `read_result()` functions. It produced a title, description, picture, and Wikipedia link. The description was 2,811 characters in that example, and `artist` and `year` were null because Wikipedia's API response does not provide them as structured artwork fields.

Thus, a basic Wikipedia source can be configured through the existing generic source settings without a new adapter for title/description/picture/link. A larger thumbnail can be requested with `pithumbsize=1200`, avoiding the need to download the original image.

### A standalone Wikipedia source has limitations

Wikipedia is useful for prose, links, and images, but its API does not directly provide reliable structured artist, year, style, or tags for an artwork. Infobox parsing would be brittle. Search can also return artists, songs, and other pages. The raw response does include `pageprops.wikibase_item`, but Artwall's generic `SourceResult` currently does not retain that identifier, and the generic details helper only understands an `id` field.

For these reasons, Wikipedia is a better **complement to Wikidata** than a complete replacement at first.

### Recommended integration

1. Keep Wikidata for structured metadata and artwork identification.
2. Request Wikidata `sitelinks` (and `descriptions` if desired) in addition to `labels|claims`.
3. For a matched artwork, use its Wikipedia sitelink to fetch the REST summary or Action API extract. Verify that the summary's `wikibase_item` is the same QID.
4. Use Wikipedia as source text for the Curator to rewrite, rather than saving the extract blindly. The Curator requires a nonempty source description and saves only a rewritten description of two to four sentences and at most 500 characters.
5. If a standalone Wikipedia source is wanted later, retain and use `pageprops.wikibase_item`, filter or verify matches through Wikidata/picture comparison, choose a language deliberately, and handle missing sitelinks, API errors, rate limits, and Wikimedia attribution requirements.

## Artwall code locations

- `backend/src/artwall/lookup/wikidata.py`: currently requests `labels|claims` and does not extract descriptions or sitelinks.
- `backend/src/artwall/lookup/source.py`: the Wikidata `FieldMapping` currently has no description mapping.
- `backend/src/artwall/lookup/search.py`: generic source search/mapping and the special Wikidata/WikiArt adapters.
- `backend/src/artwall/lookup/etiquette.py`: existing Wikimedia rate-limit pool and request-identity handling.
