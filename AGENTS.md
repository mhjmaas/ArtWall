# Artwall

## Agent skills

### Issue tracker

GitHub Issues are tracked through the `gh` CLI. See `docs/agents/issue-tracker.md`.

Before closing a ticket, add a comment summarizing the completed work and verification.

### Triage labels

The repo uses the five canonical triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.

### Releasing

When the user asks for a new version, follow `docs/agents/releasing.md`.

### Pull requests

When the user asks for a pull request, follow `docs/agents/pull-requests.md` and use `.github/PULL_REQUEST_TEMPLATE.md` for the body.

### Visual design

Use the `impeccable` skill for frontend UI design, refinement, and review. Product context lives in `PRODUCT.md`; `DESIGN.md` has the design rules and tokens, and `docs/design/` the details of each part: read the page of the part you change, and keep it true to the app. Create `.impeccable/` artifacts when establishing or refining a visual surface.

### Languages

Artwall speaks English and Dutch. No sentence for users is written in a component or a server module: `CODING_STANDARDS.md` tells under "Words for users" where messages go and how a code is added. `docs/languages/nl.md` has the rules and words of Dutch: read it before writing any. `docs/languages/README.md` tells what another language brings, and `docs/adr/0010-artwall-in-more-than-one-language.md` why it works this way.

### Reference integration

`reference/` contains `ha-framedeck`, a symlink to the sibling repository. Artwall sends to Frame TVs itself, with a copy of its TV code in `backend/src/artwall/sending/samsung/` (`docs/adr/0004-sending-directly-to-frame-tvs.md`). Do not change that copy: Artwall's own code around it is in `sending/frames/`.

## Layout

| Path | What | Language |
| --- | --- | --- |
| `backend/` | The server: scans the art root, keeps the catalog, serves the API and the built frontend. The package is in `src/artwall/` and its tests are in `tests/` | Python (FastAPI) |
| `frontend/` | The browser app: the wall, the filters, an artwork's detail page, editing, lookup, sources, and sending. Vite builds it into `backend/src/artwall/static/` | TypeScript (React) |
| `e2e/` | Browser tests that run the built frontend against a real server; a uv project of its own | Python (pytest, Playwright) |
| `home_assistant/` | The Home Assistant app: its configuration, documentation, and changelog. `repository.yaml` at the root lets Home Assistant find it | YAML, Markdown |
| `Dockerfile`, `compose.yaml` | The image that runs in Docker and as the app; `.github/workflows/` tries and publishes it | — |
| `docs/` | How to use Artwall, how it works, developing it, its design by part, its languages, and its API; ADRs and agent docs. `README.md` only introduces and installs: details go here | Markdown |
| `scripts/` | Development helpers, such as building the frontend only when it changed, and running its modules in Node; in `scripts/translations/` the spreadsheet with all translations, for whoever reads them, and taking in their answers | JavaScript (Node), Python |
| `reference/` | `ha-framedeck`, linked from the sibling repository; not part of Artwall | — |

The backend's packages in `backend/src/artwall/`, from top to bottom. A package imports only packages below it, and packages on one row do not import each other. The import-linter contract in `backend/pyproject.toml` is the source of truth.

| Package | What it holds |
| --- | --- |
| `app.py` | `create_app`, which puts the packages together and includes their routers |
| `startup.py` | What happens to the data of an older Artwall before anything uses it |
| `starting_over/` | Emptying the catalog on a user's request, with or without the settings and keys, while Artwall goes on |
| `first_setup/` | The first-time setup: whether it is finished, the step it is at, whether it asks for the language, which works were added in Artwall meanwhile, and letting the Curator try a few works first |
| `curator/` | In `curator/model/` the Curator's model: its settings, the one place that builds what talks to it, and testing it, also how it translates into the language of Artwall; in which language it writes, with what its model is told of that; whether WikiArt can be asked now; the engine that runs the Curator's tasks with their tools and limits, the steps that a task tells, as codes for users and in English for the model and the log, and the Curator's log; in `curator/tools/` the tools that any task can use, which answer with facts, and which titles of a work count when it is compared; in `curator/lists/` its suggestion of the lists, with its tool and how it runs in the background; in `curator/tools/web/` searching the web and reading its pages; in `curator/curating/` curating artwork, with what Artwall finds out about a work before it asks the model, its goal, its advice for what the tools find, the tool that says what a work from the web is, curating one work, and trying it out on many works with a report, also in another language than Artwall is in; in `curator/curating/saving/` its tool that saves details, with what Artwall accepts of them, which artist of the art a match is by, what it asks before it keeps them, and what Artwall tells below the notes; in `curator/curating/naming/` settling what the work and its artist are called in the language of the task when the match does not tell; in `curator/curating/matching/` telling whether a result is the same work, by its artist, its title, and its picture, and what a match gives the work; in `curator/queue/` the queue as it runs, how far it is, who is to blame when the model gives no answer, and its routes; in `curator/translating/` the orders for translations as they run, fetching what the sources call works and their artists, which needs no model, and their routes, translating the names of artists and lists, many at once, for an order, and translating one work: what it lacks, also right after it was curated, its title in the sources, the names that it needs, what the model is told, and what Artwall checks of a translation |
| `adding/` | The pictures to add: whether Artwall can write in the art root at all; receiving one as a stream, what is refused and why, reading what it is and what it tells about the work, its preview, cutting the crop that the user chose, and keeping it in `DATA_DIR` until a day after it was last used; what the user changed of its details; the folders on the disk to choose from and making a new one, the names that a file and a folder get, which work it is the very same file of, in `adding/alike/` the works that it shows too in another file, with the prints of the user's works that this needs and making those in the background, and saving it: writing the file so that all of it is there or nothing, and adding its work or bringing a missing one back beside the scans |
| `deleting/` | Permanent deletion of a whole work: verified image and sidecar removal, catalog cleanup, crash recovery, and coordination with scans |
| `editing/` | Checking the details that a user filled in, for an artwork or for a picture to add; saving what a user changed about an artwork, suggesting artists while one is typed, and asking whether another name is of the same artist |
| `lookup/`, `wall/`, `saved_searches/`, `folder_marks/`, `file_names/`, `language_choice/`, `lists/`, `sending/`, `shell/` | The metadata sources and looking up an artwork in them, with in `lookup/sources/` their settings, in `lookup/asking/` asking one politely, in `lookup/results/` the results and what a user takes over from them, in `lookup/wikiart/` searching WikiArt with the user's keys, signing in, and counting what it was asked in an hour, in `lookup/web/` searching the web for the Curator with Tavily or the user's SearXNG, its settings and routes, counting the searches of a month, and opening only public addresses, in `lookup/rijksmuseum/` searching the Rijksmuseum and reading its works, in `lookup/wikidata/` asking Wikidata, reading its items, and searching it for works of art, with in `lookup/in_wikidata.py` what it calls a work of another source, and an artist of whom only the name is known, in `lookup/wikipedia/` finding the article about a work and searching Wikipedia, in `lookup/linked/` reading the names of works by the pages of their matches, many at once, and in `lookup/by_artist/` listing the works that the sources have of an artist and finding those that look like a picture; what the wall and an artwork's page ask for, and Favorites; the routes for saved searches; the routes for marking what each folder holds; the routes for reading details from file names; the language that a user chose for all of Artwall, its file, and its routes; the routes of the styles, tags, and collections; sending artwork, with in `sending/frames/` connecting the Frames, what they show, the favorite, and keeping only the latest works on each, in `sending/samsung/` FrameDeck's code that talks to the TV, and practice sends for development; the browser app's page at each of its addresses, and letting only Home Assistant's gateway in |
| `scanning/`, `thumbnails/` | When the art root is scanned and what is known about it, waiting until its changes pause, and removing missing works and copies on request; making and keeping thumbnails, and serving them and the originals |
| `catalog/` | The SQLite catalog: schema, records, snapshots, in `catalog/texts/` the language that it shows names in, and the titles, descriptions, and notes of the works in each language, in `catalog/translating/` which works lack something in a language, the orders for translations with the works that wait, and in `catalog/translating/names/` the names of artists and lists, and the steps in which they go, saving the names that were found and what the Curator translated, the works that wait for that, also by themselves after another match, what is made again although it is there, what sources were asked, and what did not work, in `catalog/wall/` the order of the wall, its sections, and grouping it by more than folders, in `catalog/filters/` the Active result set with its filters and options, saved searches, folder marks and the kind they give artworks, whether file names are read and filling in what they tell, in `catalog/lists/` the styles, tags, and collections with their hidden IDs and their names in each language, what a name means, also one from a file, what each artwork has of them, what renaming and removing them changes, what tells two of one name apart and what an address has for each, in `catalog/lists/proposing/` the Curator's proposal and suggestions waiting for the user, and the artists, who are entries too but in none of the lists, in `catalog/saving/` saving an edit or what the Curator found, what stays then, and which artists the art has, how it spells them, and which of them a source shows or a user says to be one, both in `catalog/lists/artists/`, keeping the artwork whose files are missing until one returns, in `catalog/for_curator/` what the Curator may know of the art and of one work, also of what it wrote before, a copy in another language for a trial of the Curator, which follows what the user changes, and the folders of those, in `catalog/files/` the places of each artwork's identical files, telling which files moved, publishing a scan, giving what came from sidecars the language that they tell, adding one new work or bringing a missing one back without a scan, the folders with their counts, and where the artwork hangs in chosen folders, in `catalog/queue/` the Curator's queue: the works that wait for it, in their order, as they follow scans, marks, and edits, and whether translating or curating is told of first, and in `catalog/upgrades/` upgrading an older catalog step by step, with combining its copies, and with every sentence that it had for what the Curator did and for what Artwall told in its notes |
| `art_root/` | Finding images in the art root, reading them, their sidecars, and what their names tell, telling changed files and unfinished ones, describing a picture that is added, and watching it |
| `artworks/` | What an artwork is: its record, its places, the order of the wall, origins, what a sidecar tells, texts in several languages with what makes a translation outdated and what the Curator can make again, the title of the file, which is kept apart while another has its place, the starter lists of styles and tags in every language, the periods, how names and words are compared, with the words of all languages together, and how filters write them, and in `artworks/artists/` comparing the names of artists, finding those with a name like another one, and what a source tells about an artist, with what becomes of the names when two are one |
| `languages/` | The languages that Artwall is offered in, the codes that stand for any language, and the one rule for which text shows when something has one in several; telling which language a text or a sentence is in, putting quotation marks right, and which years a translation lacks or adds, and whether it is about as long as its original; in `languages/words/` the words of six languages by which names and titles are compared, such as "follower of" and "unknown", those by which a text tells its language, and how a text is written in each language that is offered |
| `core/` | Settings, the files with settings and their upgrades, how addresses carry IDs and names, the database connection, waiting while the catalog is busy or its disk fails, background work, the status feed, logging, with telling the same failure once an hour, tidy text, where sentences end, checking form input, and the codes that Artwall tells a user something with, listed in `codes.json`, with reading the sentences that an earlier one stored |

The frontend's folders in `frontend/src/`. Shared folders import no feature, features import no other feature, and only `app/` puts features together. A feature has its words in `en.ts` and `nl.ts`, a large one in its own `language/`, and the screens of `app/` have theirs in `app/language/`.

| Folder | What it holds |
| --- | --- |
| `app/` | `App`, the screens that put features together (the wall, an artwork's page, its edit panels, the ledge, the menu, Settings, and in `adding/` the pages for adding a picture), the hooks that follow the address and history, the trip along the wall to a random work, the way from one page to another, with what leaves and what comes in, the way from an artwork to a wall with other filters, and `index.css` |
| `features/wall/` | The infinite artwork wall: its hang, map, menu, groups, steps, rearranging the art when something else hangs, light and dark, and scans |
| `features/random-work/` | Random work, and loading its pictures ahead |
| `features/filters/` | The filter drawer, its options and matches, the search field, and saving a search as a collection |
| `features/detail/` | An artwork's page: hanging, navigation, label, original, favorite, the zoom from the wall, and making room for the edit form |
| `features/adding/` | Adding a picture: the plus on the ledge, choosing a file, sending it while it shows on the Frame, what is refused, and letting go of it when the page is left; the second step with where it goes and what its kind says, around the form that `app/` puts in it, saving it, and adding another; in `sending/` trying again when no answer comes, whose refusal an answer is, and how far the picture is; in `arriving/` the mat of the Frame until the picture hangs in it, with its window and the daylight, and loading the picture with its size first; in `crop/` cropping it to 16:9: the arithmetic, moving and zooming it, and what the label says; in `folders/` the field for the folder, the list of folders to choose from, naming a new one, and what a new or empty one holds; in `known/` telling that the picture hangs already or that a missing work comes back, telling which works show the same in another file, with taking over their details; in `leaving/` asking before something is lost, keeping what the user did in the browser, and going on with it later; in `dropping/` taking a file that is dropped, with the words over the wall; in `read-only/` finding out whether Artwall can write in the art root, and the page that says that it cannot |
| `features/edit/` | The form with details, which needs no artwork: what it starts from, what the user changed, whether another name is of the same artist, with its fields in `fields/`; in `found/` found values, and those of another work; editing an artwork with it: saving, and in `drafts/` keeping unsaved edits as a draft |
| `features/lookup/` | The lookup panel and its results, the fields that are saved when they are left, and saving one thing after the other; in `sources/` the metadata sources: their overview and what each has to set in Settings, the keys of WikiArt, the contact address, and choosing sources in the first-time setup; in `web/` web search |
| `features/sending/` | The send button with the choice between Frames, the send panel, and mats |
| `features/frames/` | Connecting a Frame, in the first-time setup and in Settings, and the settings of each Frame |
| `features/setup/` | Settings: the menu of its parts, the one that is open with a level deeper in it, the way up, the ways out with what is not saved yet, the focus, and the motion between them |
| `features/first-setup/` | The first-time setup: its steps with their questions and the way back and on, the motion between them, the first scan, what art was found with the ways to a first picture while there is none, and what the last step sums up |
| `features/folders/` | The folder list in Settings, where each folder is marked as art, AI images, or other |
| `features/file-names/` | The switch for reading the artist, title, and year from file names, in Settings and in the first-time setup |
| `features/lists/` | The styles, tags, and collections in Settings: adding, describing, renaming, combining, and removing them; in `proposing/` asking the Curator for suggestions, following it, looking through what it suggests, and its later suggestions |
| `features/language/` | The language in Settings and in the first-time setup: choosing it, finding the one that a new Artwall starts in, and its note in the menu |
| `features/curating/` | The Curator's notes on an artwork's label, having the Curator curate it again, and the works it tried first |
| `features/curator/` | The Curator's model in Settings and its test, the Curator's log, the Curator's page with its progress through the queue, watching it try the first works, its part of the menu and the ledge, in `translating/` how far translating is, trying again what did not work, and only translating a selection, and asking to curate more art after marking folders; in `motion/` how one work makes room for the next: keeping one that is done until the next is there, fading, and lists that move as queues |
| `features/translating/` | Translating what works from before a switch lack, or fetching their titles and artists without a model: the offer in Settings, also beside the model, how far it is, what is left, and translating again once nothing is |
| `features/starting-over/` | Starting over in Settings: what goes, what stays, and asking first |
| `components/`, `hooks/` | Components and hooks that more than one feature uses |
| `lib/` | Shared code without React: the API client and its types, what a failed request tells, the wall's state, its sections, and its filters as its headings tell them, the periods and the words for what has no name, caches, the motion tokens for scripts, and text and keyboard helpers; `lib/language/` holds the languages, how each writes numbers, times, and lists, and the messages of the shared parts and of the server's codes; `lib/navigation/` holds the address with its prefix, browser history, the places in Settings, keeping the address in Home Assistant, following the names in its filters, and the wall's place, also for the next visit |
| `styles/` | Global CSS: keeping a field in its place, fonts, tokens, surfaces, the logo, controls, the motion in a card that shows something else, the motion from page to page, words that fade in, and frames |

## Coding standards

`CODING_STANDARDS.md` defines how first-party code is written. Follow it when writing or reviewing code.

## Tests

The full suites take minutes, so while working, run only the tests for what changed. Backend tests mirror the packages and browser tests mirror the frontend's features:

```bash
uv run --project backend pytest backend/tests/<package>
uv run --project e2e pytest e2e/<feature>
```

Add `--lf` to rerun only what failed last time, and `-x` to stop at the first failure. `e2e/walk/` opens every screen in every language, so a new screen goes in it (`docs/development.md`). `e2e/home_assistant/` runs Artwall behind a stand-in for Home Assistant, and `e2e/image/` tests a built image when `ARTWALL_IMAGE` names one. Browser tests use the built frontend: after changing `frontend/`, run `node scripts/build-frontend-if-changed.mjs` first. Run both full suites once before handing the work over, with `pnpm run test:backend` and `pnpm run test:e2e`, in the background so other work can go on. Both suites already use several cores, so run only one of them at a time.

## Version control

Do not commit or push changes without explicit approval from the user first.
