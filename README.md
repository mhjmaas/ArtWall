# Artwall

Artwall is a standalone, local-first artwork gallery. This repository currently contains the first scan-to-wall slice: a recursive scanner, a SQLite catalog, a small FastAPI API, and a TypeScript/React wall styled with TailwindCSS and built with Vite.

## Run locally

Copy `.env.example` to `.env` and set your local paths:

```bash
cp .env.example .env
# Edit .env with your ART_ROOT and DATA_DIR
pnpm install --frozen-lockfile
uv sync --project backend --extra test
```

For a production-style startup, run:

```bash
pnpm start
```

This builds the frontend before starting the API server.

Open `http://127.0.0.1:8080`.

For development with live reload, run both servers in one command:

```bash
pnpm dev:full
```

The command builds the frontend once before starting both servers. Open the Vite URL it prints (usually `http://127.0.0.1:5173`), or `http://127.0.0.1:8080` for the built UI. Uvicorn reloads the backend and Vite hot-reloads the frontend; Vite proxies API requests to port `8080`.

`WIKIDATA_ADDRESS` and `COMMONS_ADDRESS` are only for tests, which run Wikidata and Wikimedia Commons on their own computer. `ART_ROOT` is only read. SQLite and generated thumbnails are written below `DATA_DIR`; neither directory needs to be shared with Home Assistant. Real environment variables take precedence over `.env`.

The catalog holds the version of its structure. Artwall does not start with a catalog of another version, and leaves it as it is. Move or remove `DATA_DIR` to scan the art into a new one.

The app scans on startup, when **Rescan art** is pressed, and automatically when supported image files are added, modified, or deleted. Filesystem events are debounced and coalesced into background single-flight scans; there is no periodic refresh timer. A changed file is first compared with the catalog, so only real differences lead to a scan. The wall scrolls sideways on every screen size. Each folder that directly holds artwork starts with its name, and a search or filters get one heading that describes them. A map on the ledge shows every folder by its size and goes anywhere on the wall. Two buttons beside it step closer or back, from two rows of artwork with labels to six, and the browser remembers the distance. **Random work** opens any artwork that matches the search and filters, from the wall or from another artwork. On phones it is in the menu. The menu at the end of the ledge tells when the catalog was last checked, holds **Rescan art**, and sets the lights to daylight or evening. They match the device's light or dark setting until one is chosen, which the browser remembers. The wall requests batches of 48 around the visible part, continuing after the previous batch where that one is loaded and from a position after a jump. Dragging along the map loads only where it rests. Only nearby artwork is in the page, and thumbnails load four at a time, nearest to the screen first. Sidecar-only changes do not trigger automatic scans.

A scan that finds no art at all, while the catalog has artwork, counts as failed. The last catalog stays with its Favorites and edits, because more likely a drive is not connected. The wall says so, and recovers when the art returns. To start over with an empty library, remove `DATA_DIR`.

A badge on the menu's button means that the catalog may be out of date: the last scan failed, changes have waited for more than 10 seconds, or the art root cannot be watched. The menu tells which, and the badge goes away with the next successful scan that has everything, once watching works. An open artwork stays open through new scans, also when its file was renamed or changed. When it is gone or no longer matches the filters, the wall returns to its place with a short notice. An artwork whose saved details no longer match stays open instead, and Previous and Next go on from the place it had, so a filtered wall can be worked through one artwork after another.

**Filters** opens a drawer above the ledge with the collections, folders, artists, styles, years, tags, and a last tab, **Kind and status**. Styles lists only those that artworks have, and artwork without one counts as "No style yet". Kind and status always lists the three kinds (Art, AI images, Other) and the five curation statuses (Curated, Unable to match, Checked by you, Waiting, Not curated), each counting the works with exactly that value, so "Art" with "Not curated" is what is left for the Curator. Nothing is hidden until a filter is chosen. Typing in the search field opens the drawer too, with everything that matches the words: artists, styles, titles, collections, folders, years, and tags. Choosing an option turns it on and clears the words, and choosing a title opens the artwork. Words match parts of titles, artists, and paths, whatever the letter case or accents, so "etretat" finds "Étretat". Artists, styles, and tags that only differ in letter case or spaces are one option. The style on an artwork's label leads to the wall of that style, like its artist. Values of one kind are alternatives, and the kinds, the search, and Favorites narrow each other. **Save as collection** keeps the search and all filters but Favorites and other saved searches under a name. Favorites and other saved searches cannot be part of one.

**Send to Frame** on an artwork offers a choice of mats, which the artwork on the page shows right away in the Frame's 16:9 shape. No Frame can be connected yet, so a send is practice: the server logs the Artwork ID and the mat, no TV is contacted, and the page says so.

**Edit** on an artwork's label, or **Add details** when its artist is unknown, turns the label into a form for the title, artist, year, style, kind, description, tags, and collections. Each field tells where its value came from. Artists are suggested from the existing ones, and styles, tags, and collections from the lists in Artwall setup. A style that is not in the list can be added with **Add style “…”**, which also adds it to the list; one that is only typed is not saved. Edits are stored in the catalog only, outlive every rescan, and are never written to the art root. Only the changed fields are saved, so two people can edit the same artwork, and the last one to save a field wins. The tags count as one field, and so do the collections. Other open windows follow. Leaving the form with unsaved changes asks first.

**Artwall setup** in the menu has a page of its own at `/setup`, with its parts at the side. **Folders** lists the art root and its folders with their number of pictures, and each folder can be marked as Art, AI images, or Other. A folder without a mark follows the one around it, which the list shows in a lighter shade, and pressing a folder's own mark again removes it. The art root counts as Other until it is marked, so marking one folder as art leaves everything else out. A summary tells how many works are art, and that the rest is never sent to a model. Marks apply at once to the artwork that is there and to new artwork when it is scanned, and change nothing but the kind: other pictures and AI images still hang on the wall. A kind chosen for one artwork in the edit form wins over its folder, also when it moves, until **as its folder** is chosen again; the list counts such works as "set by you". A single artwork that moves takes the kind of its new folder. When a folder was renamed or moved, so that the scan finds all its works again in one other folder, its marks and those inside it go along, unless that folder has a mark of its own. The marks of a missing folder are kept for when it returns. Marks are stored in the catalog only.

**Styles, tags and collections** in Artwall setup are the lists that the Curator chooses from, with the number of works of each. Artwall starts with about 40 styles and 60 tags, each with a sentence about what belongs there, and no collections, which are personal; an empty list of collections shows a few ideas. The starter lists are in `backend/src/artwall/artworks/starter_lists.toml`. A user adds, renames, and removes entries, says in a sentence what belongs in each, and switches off whether the Curator may use one: then only the user adds works to it, and works that have it keep it. An entry can exist without any artwork; the filter drawer only shows styles with works. Names that only differ in letter case or spaces are one entry, and names saved in the edit form join the lists. Tags and collections from sidecars and keywords join them too, switched off and marked "From your files". Saved searches and folders are not collections of the lists. Renaming changes the name on every artwork and in saved searches, and renaming to a name that is there asks to combine the two. Removing and combining ask first and say how many works and saved searches change, because this cannot be undone. Artwall remembers them, so a newly scanned file with an old name gets the new one and a removed name does not come back from a file, until a user adds it again. **Start from scratch** removes the entries of a list that no work has, and **Bring back the starter lists** adds the starter entries that are missing. The lists are stored in the catalog.

**Metadata sources** in the menu lists the public APIs that can be searched for an artwork's details, in search order, and has a page of its own at `/sources`. Wikidata comes first and is built in: Artwall knows how to search it, so it has nothing to set up and cannot be removed, only switched off or paced. A search asks it three times at most: its full-text search for the words, in labels of every language, limited to kinds of art (paintings, prints, woodblock prints, drawings, and other works of art), up to 5 results; then the details of all of them; then the names of their artists, movements, genres, and what they depict. Pictures come from Wikimedia Commons, 500px wide. The Art Institute of Chicago and The Met are there from the start as well. Each other source can be changed, switched off, or removed, and others can be added without code: the settings say where to search, where the answer lists its results, and which of its fields hold the title, artist, year, style, description, tags, picture, and link. A field is a name, a path such as `tags[].term`, or a template such as `https://museum.example/{image_id}.jpg`. A search that only returns IDs needs a details address with `{id}`, which is asked for up to ten results. **Test source** runs one real search with what is in the form, saved or not.

**Look it up** in the edit form searches every source that is on, with the title and the artist to start with. Each source answers by itself, so a slow or failing one does not hold back the others. Museums also answer with works that do not match, so nothing is filled in by itself. Pick a result, and each value that differs shows under its field with **Use**, which can be undone. Two buttons use all of them, or only those for empty fields. Tags are added one at a time. A value that is saved as it was found keeps the name of the source and its link as its origin, and a style that is new joins the list. On phones and tablets the results take the place of the form until one is picked. Pictures of results come through the server, at most 400px large and without being stored. The Art Institute of Chicago refuses them to servers, so its results have a link to its own page instead. Check a source's license before sharing its descriptions outside the household.

Only the server contacts sources, with nothing but the search words and what the settings say, and only when a user asks for it. An answer may take 8 seconds and 3MB, or 5MB for a picture, with 3 redirects. An API key goes where an address has `{key}`, or otherwise in the header `X-Api-Key`, and never on to another server. The sources and their keys are in `DATA_DIR/sources.json`, which only the user who runs Artwall can read. It is not part of the catalog, so keep this file to keep the sources when the rest of `DATA_DIR` is removed.

The address carries the search and every active filter as `q`, `favorite`, `folder`, `collection`, `artist`, `year`, `tag`, `style`, `kind`, and `status`, the same names the API uses. `/` is the wall and `/artwork/<artwork_id>` is one artwork among the matching ones, so a reload or a shared link shows the same result. Opening an artwork adds one entry to the browser's history, and Previous, Next, and Random work replace it. On a phone, where the filters cover the wall, opening them adds one too, so that Back closes them and keeps what was chosen. The wall's entry remembers one artwork and where it is on the screen: the first visible one after scrolling, or the one in the middle after stepping closer or back. So going back, reloading, and new scans keep that artwork in place.

Thumbnails are WebP files with a longest edge of 1280px, about 170KB each, so 80,000 artworks take about 14GB. They are made when first shown and named by their settings and the original's content hash, so duplicates share one. The folder holds at most 100,000 files and 36GB. When a new thumbnail does not fit, it is shown without being stored, and the least recently used ones make room in the background. Thumbnails that no artwork uses are removed at startup and after each scan. The browser keeps up to 512 recent thumbnails or 512MB of decoded pictures, and always keeps those near the screen.

## API

- `POST /api/rescan` scans and atomically replaces the catalog snapshot, and returns the status of the finished scan.
- `GET /api/scan/status` reports queued, scanning, completed, and failed scan states, including the latest commit timestamp and trigger. The timestamp is kept in the catalog, so it outlives restarts and failed scans. `stale` tells that the catalog may have missed changes, and `watch_error` why the art root cannot be watched. The timestamp and `count` are those of the last commit while a scan runs, and `scanned` is how many artworks it has read. `snapshot` is the number of the catalog snapshot, which saved edits change too.
- `GET /api/scan/events` streams those status and commit events over SSE for the wall, with heartbeat and reconnect support.
- `GET /api/art?limit=48` returns the first batch with its `items`, the `total` of the Active result set, and the `snapshot` number that changes with every published scan and every saved edit. The order is deterministic: folder by folder, a folder's own artworks before its subfolders, each by natural filename. Pass `after=<artwork_id>` with the last Artwork ID of a batch for the next one, or `offset=<position>` to start anywhere.
- `GET /api/art/options` returns everything that can filter the wall, each with its `count` in the whole catalog: `favorites`, the `folders` in wall order with their descendants counted, the `collections` by `source` and `name`, and the `artists`, `years`, `tags`, and `styles` by `name`. `style_choices`, `tag_choices`, and `collection_choices` list every entry of the lists to choose from in the edit form, also those that no artwork has: the styles by name, the others most used first. `kinds` and `statuses` list every kind and curation status in the drawer's order, also with a count of 0, by their value as `name`. Artwork without an artist, a year, or a style counts as "Artist unknown", "Year unknown", or "No style yet", and the years are periods such as "1600s" and "1880s". Favorites and collections have a `cover`, the `thumbnail_url` and `sha256` of one of their artworks, or `null`. Counts are worked out in the background at startup and for each snapshot, and for a saved search once it changes.
- `GET /api/art` also takes the filters `q`, `folder`, `collection`, `artist`, `year`, `tag`, `style`, `kind` (`art`, `ai-image`, `other`), `status` (`curated`, `unable-to-match`, `checked-by-you`, `waiting`, `not-curated`), `favorite`, and `title`, which looks for words in titles alone. All but `q`, `favorite`, and `title` can be repeated for alternatives. An artist, a year, a tag, or a style that does not exist matches nothing; another kind or status returns status 422.
- `GET /api/art/sections` lists every `folder` that directly holds artwork and its `count`, in wall order, with the `snapshot` they are from. An empty name is the art root.
- `GET /api/art/position?id=<artwork_id>` takes the same filters and returns the artwork's `position` in the Active result set, counted from 0, or `null` when it is not in it. `id` is its present Artwork ID, also when asked by one from before its file was renamed or changed, or `null` when it is gone. `snapshot` is the one this is about.
- `GET /api/art/random` takes the same filters and chooses any matching `artwork`, each with the same chance, with its `position`, or returns `null` when nothing matches. Pass `leave_out=<artwork_id>` to not get that artwork again, unless it is the only match.
- `PUT /api/art/{artwork_id}/favorite` accepts `{"favorite": true}` or `{"favorite": false}` and persists that attribute in the catalog.
- `PATCH /api/art/{artwork_id}` saves what a user changed and returns the artwork like `GET` does, with the user as the origin of each change and `checked-by-you` as its curation status. It accepts any of `title`, `artist`, `year`, `style`, `kind`, `description`, `tags`, and `collections`. What is left out stays, and `null` clears the artist, year, style, or description. A `kind` is the artwork's own, which wins over its folder, and `null` lets it follow its folder again. The title is required, the year is a whole number from 1 to 2100, the style is one of the `style_choices` or was looked up, and tags and collections are complete lists of names. `found` names the `reference` of the result that a value came from, as in `{"title": "…", "tags": {"beds": "…"}}`. A value that is still as the source has it gets that source as its origin, and otherwise it is the user's. References work for 24 hours, until Artwall restarts, or until 1,000 newer results. An Artwork ID from before the file was renamed or changed works too. Invalid values return status 422 with a `msg` for each field in `detail`.
- `GET /api/sender` tells where artwork is sent to: the name of the `target`, or `null`, whether it is `practice`, and the `mat_types` and `mat_colors` to choose from, which differ per TV. `width_percent` is how wide a mat is, of the screen's width at both sides and of its height above and below. `value` is a color as `#rrggbb`.
- `POST /api/art/{artwork_id}/send` accepts `{"mat": {"type": "shadowbox", "color": "polar"}}` with the `id` of a type and a color, or `{"mat": null}` for none. It returns `practice` and a `message` about what happened, or status 502 when the artwork was not sent.
- `GET /api/sources` lists the metadata `sources` in search order. A source has a `name`, `enabled`, the `search_address`, the `results_path`, the `details_address`, and the `fields` with a mapping for each detail. `has_key` tells that a key is stored, which no answer ever contains.
- `POST /api/sources` adds one at the end, and `PUT /api/sources/{id}` replaces its settings. A `key` that is left out stays as it is, and `null` removes it. When an address goes to another server, a stored key has to be entered again. Invalid settings return status 422 with a `msg` for each field. `PUT /api/sources/{id}/enabled` accepts `{"enabled": false}`, and `DELETE /api/sources/{id}` removes the source with its key.
- `POST /api/sources/test` searches for `words` with the given settings, without storing them. With the `id` of a source it uses the stored key. It returns a `message` for the user, the `first` result, and the `problem`: `address`, `key`, `results`, `mapping`, or `null`.
- `POST /api/sources/{id}/search` searches one source that is on for `words`, and returns up to ten `results` with a `reference`, `title`, `artist`, `year`, `style`, `description`, `tags`, `picture_url`, and `link`. Status 502 tells in `detail` why the source could not be searched.
- `GET /api/lookup/pictures/{reference}` returns the picture of such a result as WebP, or status 502 when the source has none that can be shown. It takes no addresses.
- `GET /api/folders` lists the art root as `root` and its `folders` in wall order: the `path`, empty for the art root, the `count` of pictures in it and below it, how many of them have a kind of their `own`, its `mark` or `null`, and the `kind` that it gives, its mark or the one around it. `summary` counts the artworks by kind.
- `PUT /api/folders/mark` accepts `{"folder": "Albums", "kind": "art"}`, with `ai-image`, `other`, or `null` to follow the folder around it, gives its artworks the kind at once, and answers like `GET`. A folder without artwork returns status 404.
- `GET /api/lists` returns the `styles`, `tags`, and `collections` of the lists, each by name with its `description`, `curator_may_use`, `from_files`, the `count` of works that have it, and the number of saved `searches` that filter by it.
- `POST /api/lists/{list}` adds `{"name": "Tonalism"}` to `styles`, `tags`, or `collections`; a name that the list has in some spelling returns status 409. `PATCH /api/lists/{list}` accepts the `name` with a `description`, `curator_may_use`, or both.
- `POST /api/lists/{list}/rename` accepts `{"name": "evening", "to": "Dusk"}` and renames the entry on every artwork and in saved searches. A name that the list has already returns status 409, unless `"combine": true` asks to combine the two. `DELETE /api/lists/{list}?name=evening` removes the entry, and takes it off every artwork and saved search. Both are remembered for newly scanned files.
- `DELETE /api/lists/{list}/unused` removes the entries of a list that no artwork has, and `POST /api/lists/starter` adds the starter entries that are missing. Every one of these answers like `GET`.
- `GET /api/saved-searches` lists named saved searches. `POST /api/saved-searches` creates one; `PUT` and `DELETE /api/saved-searches/{name}` update or remove it. Saved searches are stored in the catalog SQLite database.
- A saved search accepts `name`, `query`, `folders`, `collections`, `artists`, `years`, `tags`, `styles`, `kinds`, and `statuses`. Its collections use the existing source-qualified `sidecar:name` form. Selecting it as `collection=saved-search:name` evaluates its predicate against the current catalog.
- `GET /api/art/{artwork_id}` returns one catalog entry with everything that is stored about it. Beyond what wall batches have, that is:
  - `description`, `style`, and `curators_notes`, each `null` when there is none.
  - `kind`: `art`, `ai-image`, or `other`: its own kind, or else what its folder gives it, which is `folder_kind`.
  - `curation_status`: `not-curated`, `waiting`, `curated`, `unable-to-match`, or `checked-by-you`.
  - `origins`: where the `title`, `artist`, `year`, `style`, `kind`, and `description` came from, and each of the `tags` and `collections` by name. An origin has the `type` `file`, `user`, `source`, or `curator`, and a source also has a `name` and a `link`. It is `null` for a field that nobody filled in; a cleared one has the user as its origin.
  - `removed_tags` and `removed_collections`: the names that a user took off.
- Artwork IDs contain the full source SHA-256 and normalized POSIX relative path.
- `GET /api/art/thumbnail?id=<artwork_id>` returns a WebP thumbnail with a longest edge of 1280px, made on demand. Smaller originals are not enlarged.
- `GET /api/art/original?id=<artwork_id>` returns the original bytes without modifying them.
- `GET /api/health` is a lightweight launch check.

## Package

Build the frontend and Python distributions with:

```bash
pnpm run package
```

The Python distributions are written to `backend/dist/`.

## Tests

```bash
pnpm install --frozen-lockfile
uv sync --project backend --extra test
uv sync --project e2e
pnpm run test:backend
pnpm run test:e2e
```

`backend/tests/` holds the backend's unit and API tests, grouped like the packages they test. `e2e/` holds the browser tests, a uv project of its own: each starts the real standalone server with a fixture art root and a temporary private data directory, then drives the app in Chromium. `test:e2e` builds the frontend first when it changed since the last build, because the server serves it.

Both suites run on several cores with pytest-xdist: the backend tests on every core, the browser tests on at most six. To run tests one at a time, for `pdb` or `-s`, add `-n0`. To run only some of them, give pytest their folder or file:

```bash
uv run --project backend pytest backend/tests/lookup
uv run --project e2e pytest e2e/detail/test_favorites.py
```

Use `pnpm run typecheck` to check the TypeScript frontend without building it.

If Chromium is not installed, run `uv run --project e2e playwright install chromium` first.
