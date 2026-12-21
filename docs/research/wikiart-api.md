# WikiArt API investigation

## Sources

- Official API page and current plan limits: https://www.wikiart.org/en/App/GetApi
- Documentation linked by that page (its own heading says **Document is obsolete**): https://docs.google.com/document/d/1T926unU7mx9Blmx3c8UE0UQTnO3MrDbXTGYVerVQFDU/edit
- Older JSON API document, which warns that the website changed in 2016 and some functions may not work: https://docs.google.com/document/d/1Vxi5lQnMCA21dvNm_7JVd6nQkDS3whV3YjRjbwWPfQU/edit
- Official terms of use: https://www.wikiart.org/en/terms-of-use
- Live requests to the official `www.wikiart.org` API during this investigation. Credentials and session values are intentionally not reproduced here.

## Verified API behavior

### Authentication and limits

The documented login request is:

```text
GET https://www.wikiart.org/en/Api/2/login?accessCode={accessCode}&secretCode={secretCode}
```

A successful live login returned JSON with these fields (values redacted):

```json
{
  "SessionKey": "<redacted>",
  "MaxRequestsPerHour": 400,
  "MaxSessionsPerHour": 10
}
```

The documentation says to create a session when the application starts and add its value to later request URLs as `authSessionKey={sessionKey}`. An independent client implementation also uses `SessionKey` from login and `authSessionKey` on later requests; the official documentation is the primary source for this flow.

The official API page currently lists the free plan as **4 requests/second, 400 requests/hour, and 10 sessions/IPs/hour**. The older document contains different limits and should not be used for pacing.

Live read requests to `PaintingSearch` and `Painting` also worked without a session, and an invalid `authSessionKey` was ignored for `PaintingSearch`. Thus the documented session flow is real, but these particular read endpoints should not be assumed to require authentication. A login failure returned HTTP 500 with an exception payload; an integration must not echo that payload because it can contain the submitted credentials.

A default Python urllib user agent received Cloudflare error 1010 in this environment, while browser-like and `Artwall` user agents succeeded for read requests. This is an observed compatibility issue, not a documented API requirement; test the actual `httpx` client before rollout.

### Search and details

Use the current `/api/2` endpoints, not the older `/App/Painting/ImageJson` endpoint:

```text
GET https://www.wikiart.org/en/api/2/PaintingSearch?term={query}&imageFormat=Blog
GET https://www.wikiart.org/en/api/2/Painting?id={id}&imageFormat=Blog
```

`PaintingSearch` returns an object with:

- `data`: a list of painting-short objects;
- `hasMore`: whether another page exists;
- `paginationToken`: a token for the next page.

Observed results contained `id`, `title`, `artistName`, `artistUrl`, `artistId`, `completitionYear`, `image`, `width`, and `height`; `url` was null in search results. Artwall only needs the first ten results, so pagination is not necessary for its lookup UI.

`Painting` returns the full painting object. Observed fields include `id`, `title`, `url` (the artwork slug), `artistName`, `artistUrl`, `completitionYear`, `image`, `description`, `styles`, `genres`, `tags`, `media`, `dictionaries`, and dimensions. A full WikiArt page can be constructed from the details values as:

```text
https://www.wikiart.org/en/{artistUrl}/{url}
```

The `imageFormat=Blog` parameter produced a `!Blog.jpg` thumbnail when available. Some images were returned as the original URL instead, consistent with the documentation's fallback behavior. Artwall's existing picture proxy can download either form and resize it to WebP, subject to its existing size limits.

### The works of an artist

Tried on 2026-12-21, without a session:

```text
GET https://www.wikiart.org/en/api/2/PaintingsByArtist?id={artistId}&imageFormat=Blog
```

- It returns 60 painting-short objects to a page, with `hasMore` and `paginationToken`. Alfred Sisley has 471 works in 8 pages, and Pierre-Auguste Renoir 1,413 in 24.
- The documentation also shows `artistUrl=` in place of `id=`, which answered 404, "Artist not found".
- `paginationToken` is URL-encoded already. Encoding it again answers with status 500, "Padding is invalid and cannot be removed."
- No request finds an artist by name. `PaintingSearch` with the name returns works with `artistName` and `artistId`, the first of which can be by somebody else, such as portraits.
- `PaintingSearch` found nothing for "Karl Hagemeister", so not every artist can be listed.

## Fit with Artwall

Artwall's generic source system already provides configurable search/details URLs, a result-list path, field mappings, server-side key storage in `DATA_DIR/sources.json` (mode 0600), response caching, picture proxying, and request pacing. Most WikiArt fields fit its mapper:

| Artwall field | WikiArt mapping |
| --- | --- |
| title | `title` |
| artist | `artistName` |
| year | `completitionYear` |
| style | `styles[]` (Artwall keeps one style) |
| description | `description` |
| tags | `tags[]` |
| picture | `image` |
| link | `https://www.wikiart.org/en/{artistUrl}/{url}` |

The generic system cannot represent WikiArt's two credentials and login/session exchange. Its single `key` can be substituted into a URL or sent as `X-Api-Key`, but there is no second secret, login request, or session store. Hardcoding access and secret codes into source addresses would also expose them through the source API and defeat the existing redaction protections.

A no-key generic source is possible as a stopgap because the read endpoints worked without a session, but it does not satisfy the requested credential support and does not enforce WikiArt's hourly limits.

## Recommended implementation shape

Add a dedicated WikiArt adapter/built-in source rather than forcing the login flow into the generic URL mapper:

1. Store an access code and secret code as two server-only secret fields, following the existing `sources.json` permissions and “never return stored secrets to the browser” behavior.
2. Add a shared session manager (preferably owned by the app-lifetime `Courtesy` object or a dedicated service), with locking so concurrent lookups do not each log in. Reuse one session; do not log in for every search or picture request. Session expiry is not documented in the supplied material, so this needs a conservative refresh policy.
3. Use `authSessionKey` on authenticated requests, while explicitly handling the observed unauthenticated read behavior. Provide a credential test that validates login and reports a safe key error without response-body leakage.
4. Reuse the existing result mapping and picture proxy, with WikiArt-specific endpoints and limits. Extend secret redaction to cover both credentials and the session token in URLs, JSON, errors, logs, and cache keys.
5. Add an hourly request budget in addition to the existing per-minute/concurrency pacer. The current `Limits` model only has `per_minute` and `at_once`; 240 requests/minute alone would exceed 400/hour. Also account for the 10-sessions/hour limit by never creating a session per request.
6. Bound details fan-out. The generic search path can request details for ten results, meaning eleven API calls per lookup before pictures. On the free tier, either fetch details only for a small number of results, fetch them lazily after selection, or rely on a carefully bounded cache. This is a product/rate-limit decision that should be settled before enabling the Curator to search WikiArt automatically.
7. Update the source form/API for the two credential fields and fixed WikiArt settings, and add fake-server tests for login reuse, mapping, redirects, redaction, invalid credentials, rate limits, and manual/Curator searches. Review the official terms before displaying or sending copyrighted images: WikiArt says its collection includes both public-domain and copyright-protected works and describes low-resolution copies as unsuitable for commercial use.
