# Artwall

Local-first personal artwork gallery context and vocabulary.

## Language

**Artwork ID**:
What tells an artwork apart: the SHA-256 hash of its whole file. Identical files share it, and moving or renaming a file does not change it. An artwork whose file changes gets a new one, and its earlier IDs keep leading to it, as do IDs from when they had a path too.
_Avoid_: filename, path

**Catalog freshness**:
The age of the last scan that was committed to the catalog, rather than a guarantee that current artwork files are reflected.
_Avoid_: real-time catalog

**Stale catalog**:
A catalog that may have missed changes to artwork, because the last scan failed, changes are waiting for longer than usual, a file is unfinished, or the art root is not watched. Sidecar changes never make it stale.
_Avoid_: outdated index, dirty

**Unfinished file**:
A new or changed file whose picture is not all there yet, such as while it is copied. Scans leave it out until it is finished, or until it has stayed the same for so long that it must be damaged. Artwork that the catalog already has stays as it was until then.
_Avoid_: partial, corrupt file

**Artwork**:
A picture in the art root, with one entry in the catalog. Identical files are one artwork, whatever they are called and wherever they are. Scanning and editing details do not change or move a file. A user can explicitly delete the whole artwork from the app, including its files and matching sidecars.
_Avoid_: asset, media item, duplicate

**Place**:
A file of an artwork, by its folder and name. An artwork hangs in the first of its places in the order of the wall, or with a folder filter in the first one inside those folders. The file details list them under "Places" when there are several. The interface calls a file a copy where it is about the files that a work has besides another one.
_Avoid_: location, instance

**Missing copy**:
A place whose file is gone while the artwork has another one. It counts for nothing but the mark of its folder, until it returns or a user removes it for good.
_Avoid_: deleted copy, broken link

**Missing work**:
An artwork without any file left, such as while a drive is not connected. It is in no wall, count, filter, or search. Everything that is stored about it is kept without a time limit, and it gets that back when a file with the same content returns, anywhere. Adding that file from the app brings it back too. What a user changes in the lists meanwhile changes on it too. A user can remove a missing work for good individually, or remove all missing works and copies together through the existing bulk action.
_Avoid_: orphaned, absent, archived

**Active result set**:
The artworks matching the current text query and active filter groups, in deterministic catalog order. The words of a query are looked for in every language that an artwork has, so the same query finds the same artworks after a switch to another language.
_Avoid_: current page

**Random work**:
Any artwork of the Active result set, each with the same chance, but not the one that was open last unless it is the only one.
_Avoid_: shuffle, surprise me

**Infinite artwork wall**:
A continuously loaded browsing surface for an active result set, rather than a fixed paginated grid.
_Avoid_: infinite feed

**Section**:
A stretch of the wall with a heading at its start: a folder in which artwork hangs, or a style, artist, year, tag, or collection, by the Grouping. With a folder filter, or one saved search that has folders, it is one of those folders. The art root's own artwork has no heading, unless a search or filters give it one. Works without a style, artist, year, tag, or collection are the last section. Two entries that have the same name in the chosen language are still two sections, and say what tells them apart. The interface says "group".
_Avoid_: room

**Grouping**:
What the sections of the wall are. The kind of filter with the most picks decides, and otherwise what the user chose under "Group the wall by", which is Folder at first and remembered on the device. Favorites and saved searches count as collections. By tag or collection, a work hangs in every section that it belongs to, so the wall has more places than works.
_Avoid_: sorting, view

**Wall map**:
The strip on the ledge that shows every section by its size and the position on the wall, and moves the wall there.
_Avoid_: scrollbar, minimap

**Filter drawer**:
The surface that opens above the ledge to find and choose filters, with one tab for each kind.
_Avoid_: filter panel, sidebar

**Period**:
A stretch of years that filters artwork as one option, such as "1600s" or "1880s": longer for early art and a decade from 1850 to 1949. It covers the same years in every language, and only its words differ. Artwork without a year is in "Year unknown".
_Avoid_: era, date range

**Matches**:
Everything that has the words of a search in its name, in any language, of every kind: artists, styles, titles, collections, folders, years, and tags. Those with the words in the name on the screen come first, and the others show the name that matched as well. Kinds and curation statuses are not among them. The wall shows the Active result set for the same words.
_Avoid_: suggestions, results

**Cover**:
The small picture of one artwork that stands for a collection among the filters.
_Avoid_: icon, preview

**Distance**:
How far the viewer stands from the wall, as a number of rows: two when closest, six when furthest. A user steps closer or steps back.
_Avoid_: zoom, density, grid size

**Wall anchor**:
The artwork that holds the wall in place, by Artwork ID, with where it is on the screen: the first visible one after scrolling, or the one in the middle after a step. It keeps the same artwork in view when the window, the catalog, or the page changes. A wall at its very start has none and stays at its start.
_Avoid_: scroll position, page number

**Sidecar**:
A JSON metadata file associated with an artwork, optionally defining its title, artist, year, description, tags, and collections. It can tell in which language all of them are.
_Avoid_: metadata file

**Curator**:
The optional language model that a user connects to fill in the details of artworks. It looks them up in the sources, and on the web as well when the user set up web search. It writes in the chosen language, so that a work has all of its texts in that language once it is curated. It never changes what a user filled in, cleared, or removed.
_Avoid_: AI, assistant, bot

**Artist**:
Who made an artwork, as one entry for all of their works, with a name for each language, such as Hieronymus Bosch and Jheronimus Bosch. Another artist for a work counts in every language, and another name for the artist in one. Where Wikidata knows who they are, Artwall keeps that too: two artists who are the same person there become one, and two who are not stay apart, also with the same name. When a user gives a work an artist of another name, Artwall asks whether it is the same artist, and only a yes changes their other works. An artist is not in the lists.
_Avoid_: painter, creator, maker

**Style**:
The one art style of an artwork, such as "Impressionism", or none. Anything more is a tag.
_Avoid_: movement, genre

**Lists**:
The styles, tags, and collections that a user sorts their art into, each entry with a name and a sentence about what belongs there for each language, and whether the Curator may use it. An entry stays the same one whatever it is called, and Artwall understands its name in any language. Artwall starts with the starter lists of styles and tags. Saved searches and folders are not in them.
_Avoid_: vocabulary, taxonomy, categories

**Picture to add**:
A picture that a user chose to add and has not saved yet. It waits with Artwall, outside the art root, until it is saved or cancelled, or until a day after it was last used. It is no artwork yet.
_Avoid_: upload, pending artwork

**Crop**:
The 16:9 part of a picture that a user chose while adding it. Artwall saves it as a file of its own, and keeps neither the rest of the picture nor where the crop was.
_Avoid_: cutout, edit, trim

**Kind**:
What a picture is: Art, AI image, or Other. It is what the marks of its folders say, unless a user chose a kind for the artwork itself, and Other until something says otherwise. Of different marks, AI images wins over Other, and both win over Art. A picture that moves out of an AI images or Other folder does not become Art by that. Only art is ever sent to a model.
_Avoid_: type, category

**Named work**:
An artwork whose file name tells the artist and the title, and sometimes the year: "Artist - Title (Year)".
_Avoid_: scraped name, naming convention

**Reading file names**:
Filling in the artist, title, and year of named works from their file names. The first scan switches it on when many files are named so, and a user can switch it on and off. What was read has the file as its origin.
_Avoid_: scraping, parsing

**Folder mark**:
What a user said a folder holds: Art, AI images, or Other. A folder without one follows the one around it, and the art root counts as Other until it is marked. A folder that neither has nor follows a mark does not count for a work that is also in a marked one. A mark goes along when its folder is renamed or moved, and waits while the folder, or any file of it, is missing. A new or empty folder that a user adds art to can get its mark there.
_Avoid_: folder type, label, tag

**Settings**:
The page, opened from the menu, where a user sets up what Artwall works with, one part at a time: the folders, the lists, the metadata sources, the Frames, the Curator's model, the Curator's log, and starting over. A part can have a level deeper in it, such as a single source.
_Avoid_: Artwall setup, preferences, onboarding

**First-time setup**:
The seven steps that open by themselves on the first visit: the language, the folders, a Frame, the Curator's model, the sources, the lists, and a summary to start from, with the Curator or straight to the wall. The server keeps whether it is finished and the step it is at, so that "Finish setting up" in the menu goes on there. Somebody who has a language already, as after starting over without the settings, is not asked for it and has six. While the art root is empty, the step with the folders offers to add a picture.
_Avoid_: onboarding, wizard

**Starting over**:
Emptying the catalog on a user's request, so that Artwall scans the art and opens the first-time setup as if it had just been installed. The settings and keys go too only when the user chooses that. The art and its thumbnails stay, and so does one copy of the old catalog.
_Avoid_: reset, wipe, factory reset

**Curation status**:
How far an artwork's details have come: Not curated, Waiting, Curated, Unable to match, or Checked by you. It is about the work, not about a language. A user who saves details has checked them. The filters also list Match not confirmed beside these, which is a mark of the match and no status. Filling in details while adding art only counts as checking when the artist, year, style, and description are all there.
_Avoid_: state, progress

**Origin**:
Where the stored value of a field, or a single tag or collection, came from: the file with its sidecar, the user, a source with its name and link, or the Curator, which names the source and its link too for a description that it rewrote or a title that it translated or kept from a source's. A cleared field has the user as its origin, and a field that nobody filled in has none. There is one value with one origin for each language, not a value for each origin. Who said that a work is by an artist is apart from who gave each name of that artist.
_Avoid_: provenance, override

**Translation**:
What a detail of an artwork says in one language, including the name that is usual there. The title, the artist, the description, and the Curator's notes have them, and so do the entries of the lists. The names of an artist and of an entry are kept once, for all of the works that have it. A detail without one in the chosen language shows another one, and the form says in which language that is. What a user types or clears counts for the chosen language only, but another artist, or none, for every language. A title that is cleared in a language shows the one of another language there. What a user typed goes before what a source gives, and that before what the Curator makes of it.
_Avoid_: localization, localized version

**Outdated translation**:
A translation that was made from a text that has changed since, or that belongs to an earlier match. It is still shown until the Curator makes it again. What a user typed is never outdated.
_Avoid_: stale, invalid

**Order for translations**:
What a user asks for to get what is missing or outdated in the chosen language: for everything, the works on the wall, or one work. It takes art that was curated or checked, also without a match. First Artwall reads the names from the pages of the matches, which needs no model and is all that an order does without one. Then the Curator translates the names of artists and in the lists, and then the texts of each work. An order for everything also takes the suggestions for the lists that wait, and a proposal that is not decided on. Once nothing is missing, a user can order to translate again what the Curator translated or kept, which stays until the new text is saved. It never looks for another match. It keeps its own language after a switch, until it is done or the user stops it. When the model is taken away, it waits for another one. The works and names that failed three times are told afterwards, until they are translated, by another order or in another way. Those that only could not be translated again keep what they had, and are not told.
_Avoid_: translation job, batch, retranslation

**Language not known**:
What Artwall keeps about a text when nobody told its language, such as one from a file name, or from a sidecar that does not say it. It is not taken for any language, but it only counts as missing in the others than English, until the Curator tells which one it is, or a line that is added to the sidecar does. A user who clears such a text removes it for every language.
_Avoid_: neutral, default language

**Source**:
A public or local API that Artwall may search for the details of an artwork, as the user set it up: its addresses, and which of its fields to use. Wikidata, the Rijksmuseum, WikiArt, and Wikipedia are the built-in sources, which Artwall knows how to search without such settings. WikiArt needs two free keys of the user, and is off without them. The Curator asks it only for works that no other source has. Wikipedia is mainly for more accurate descriptions of works that another source found. Its results only may be the right artwork. Web search is not a source, but each website on which the Curator found a work is named like one, as the origin of what it gave.
_Avoid_: provider, integration, plugin

**Web search**:
The Curator's last way to find a work, when no source has it: it searches the web with Tavily, or with a SearXNG that the user runs, reads the pages, and compares their pictures with the user's. It is off until a user sets it up, and while it is off the Curator does not know that it exists. Looking a work up by hand never uses it.
_Avoid_: internet search, browsing, web source

**Lead**:
A page or a picture that a web search found. It is never a match by itself, because the title of a page is often not that of the work. The Curator reads the page, and says what the work is with the exact words there, which Artwall checks. What passes is a result like that of any source.
_Avoid_: hit, search result, candidate

**Lookup**:
Searching the sources for the details of the artwork in the edit form, or of a picture to add, for the user to pick a result and to choose which of its values to use. A title that they use comes in every language that the source has, but never replaces what they typed in another one.
_Avoid_: match, import, autofill

**Curator's model**:
The language model that does all of the Curator's work, reached at an address that speaks the OpenAI chat completions format, on the user's own network or online. Artwall connects to the address first, and the user chooses from the models that it lists. Testing it tells in plain words what it can do; the test advises and never blocks. When Artwall is not in English, the test also translates a made-up text and shows it, because only a reader can tell whether it is good.
_Avoid_: LLM, provider, endpoint (in the interface)

**Curator's task**:
One short run of the Curator with a goal, the tools it may use, and limits on its model requests and time. Each starts with a fresh conversation. Its tools report steps in plain words, and the steps of the latest task on an artwork are kept with it.
_Avoid_: job, agent run (in the interface)

**Evidence**:
What Artwall finds out for a task by itself, before the Curator is asked: for a work of art what is stored about it, what a save can change, its picture, and what the sources have that can be the same work. The Curator gets it with its request, and judges.
_Avoid_: context, prefetch

**Advice**:
What a task tells the Curator to do in a situation that a tool names, such as that Artwall recognized the work. The tools themselves only tell facts, so that every task can use them.
_Avoid_: hint, prompt

**Curator's queue**:
The works of art that wait for the Curator, stored in the catalog: first those for which a user pressed Curate again or Translate, then those a user chose or added, then the rest folder by folder in the order of the wall. Each waits with what the Curator is to look at (the details from the sources, style, tags, collections), each only where it is missing or all of it again, and with the status that it had before, which it keeps when a new run finds no match. A work leaves it once the Curator saved what it found, gave up after three tries, or the work is missing or no art any more. A work without a match joins it again when its picture changes. A missing work gets the status back that it had before it waited, and joins the queue as new art does when it returns and is Not curated. A work also joins it by itself, at the end, to replace its outdated translations after it got another match. An order for translations waits in it too, among what a user chose, and a work that only waits for a translation keeps its curation status. While WikiArt was asked as often as it allows in an hour, the Curator goes on without it, and a work for which it then has no confirmed match stays in the queue until WikiArt can be asked again, while the others go on, which is no try. Its first run starts only when the user starts it, and it can be paused.
_Avoid_: job queue, batch (in the interface)

**Proposal of the lists**:
The complete lists of styles, tags, and collections that the Curator proposes after it studied most of the art, each entry with a reason and marked Starter or New, which the interface calls "The Curator’s suggestion". Nothing changes until the user uses it.
_Avoid_: taxonomy, generated lists

**Suggestion**:
An entry that a later proposal of the lists offers because the lists lack it, once a proposal was used, or that the Curator offers for the works it curates, with the number of those works. It waits on the lists until the user adds it, which gives it to those works, or dismisses it, and a dismissed one is not offered again, also not in another language as far as Artwall can tell. It shows in the language in which the Curator wrote it, until an order for translations.
_Avoid_: recommendation

**Curator's log**:
The full record of the 100 latest tasks, which a user can switch on in Settings to find out why the Curator did something: what was sent to the model, what it wrote, and the tools it called. It stays on the computer, and switching it off removes it.
_Avoid_: trace, debug log

**Curator's notes**:
The Curator's short explanation of what it found and why, in plain text, with its short reasons, such as why a result was another work. Below it stand sentences of Artwall's own about the latest run that succeeded, such as that the match is not confirmed. Those are always in the chosen language, while the Curator's words wait for an order for translations. When the Curator gives up on a work, its notes stay, and Artwall tells why below them.
_Avoid_: comments, log

**Match**:
A result that a source returned in the Curator's task and that the Curator says is the same work as the user's. Its title, artist, and year are saved with the source as their origin, but an artist that the art has already keeps the name that it has there. Without a match, the work is "Unable to match", and the results that the Curator considered are kept with it. When the match names no year, that can come from another result in which Artwall recognized the work, by the same artist and with the same title. A title is the same when a source, the file, or the user gave it, in any language. One that only the Curator translated counts as another title. A result with another title than the file's, also one that only says more, is only a match once the Curator has looked at both pictures. When its model sees no pictures, it is a match only by the same artist and when Artwall recognized the work by its details, which the notes say. A result under another artist's name than the file's needs one of the two as well: the Curator has looked at both pictures, or Artwall recognized the work.
_Avoid_: hit, identification

**Match not confirmed**:
The mark of a work whose details come from a match that no picture confirmed: Artwall did not recognize the work in the picture of the result, often because the source gave none. Only that recognition confirms a match. For a work from the web, it is not enough: a page can show other works too, so the title needs a proof as well, which is the caption of the recognized picture, the name of the user's file, or another website that shows the work. That the Curator looked at both pictures and found the same work does not. The work is curated, or waits to be curated again, and its details are saved as for any match. The mark goes away when the user checks the work, or when a later run confirms the match. A work without the mark can have been curated before Artwall kept it.
_Avoid_: uncertain, unverified, doubtful

**Print**:
A very small gray copy of a picture without its plain border, which Artwall keeps to tell how close pictures are, in place of the picture itself. The closest pictures among an artist's works help to find a work that its file calls by a wrong title. Closeness is never a match by itself, because works that are only alike can be as close. Artwall also keeps one of each of the user's own works, to notice when a picture to add is there already.
_Avoid_: fingerprint, hash, embedding

**Details of a picture**:
Up to 500 small spots of a picture, such as the ends of strokes, by which Artwall recognizes the same work in another picture, also when a part was cut off, a frame is around it, or its colors differ. Another version of a painting does not share them. A soft picture has too few to tell. Not to be confused with the details of an artwork, such as its title and artist. When a picture to add shares them with a work, Artwall says that the user may have it already.
_Avoid_: features, keypoints, descriptors

**Trial of the Curator**:
Curating many works with the connected model in each way of working, into a report page on which the owner marks what it found, and how it wrote it in the chosen language, right or wrong, without changing the catalog.
_Avoid_: benchmark, evaluation

**Favorite**:
An artwork marked as a personal shortcut, distinct from a collection.
_Avoid_: bookmark, star

**Frame**:
A Samsung The Frame that a user connected, known by a name of the user's own. Artwall sends to it directly, knows it again at another address, and keeps only the latest works that it sent on it. "On the Frame" is the artwork that it shows now, which has the red dot. "The TV" is what the user has in the room: it is off, asks a question, or has settings. The frame around a picture on the wall is written with a small letter.
_Avoid_: device, screen, display

**Favorite Frame**:
The one Frame that sending goes to, marked with a star, because the heart is for a Favorite, which is an artwork. The first Frame is it by itself, and with one Frame nothing mentions it. Choosing another Frame while sending makes that one the favorite, on every device.
_Avoid_: default, primary, selected Frame

**Mat**:
The border that the Frame shows around a whole artwork, as a type and a color. Which ones exist differs per TV, so the sender tells. An artwork can also be sent without one. A work that does not fit 16:9 starts with one: the mat it has on that Frame, or else the last one sent to it. A work that fits starts without.
_Avoid_: matte, passe-partout, border

**Sender**:
What sends an artwork to one Frame. The interface only knows what the sender tells about itself: its mats, and what came of a send.
_Avoid_: integration, broker

**Practice send**:
A send that contacts no TV, for development and tests. Its result always says so, and it never marks the artwork as the one on the Frame. The interface never offers it: while no Frame is connected, it only shows how a mat looks.
_Avoid_: demo, dry run

**Draft**:
Unsaved edits of an artwork, kept in the browser where they were made until they are saved or dropped. The form offers them when it opens again, and saves them in the language that Artwall had when they were made.
_Avoid_: autosave, revision

**Collection**:
A user-visible grouping of artworks. Artwall supports physical folders, sidecar-defined collections, and saved searches; collection identity includes its source and name, so same-named collections from different sources remain distinct.
_Avoid_: album, gallery

**Saved search**:
A named, reusable filter preset that produces a collection of artworks by evaluating its predicate live against the current catalog.
_Avoid_: bookmark, favorite
