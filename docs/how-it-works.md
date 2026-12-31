# How Artwall works

What happens behind the interface, for whoever runs Artwall or works on it. [Using Artwall](guide.md) tells how to use it, and the [decision records](adr/) tell why it is made this way.

## Where everything is kept

| Where | What |
| --- | --- |
| `ART_ROOT` | Your art. Scanning and editing details do not change or move it. A user can explicitly delete a whole work, including its image files and matching sidecars |
| `ART_ROOT/.artwall-data/thumbnails` | Small copies of the pictures. Remove them whenever you like |
| `DATA_DIR/catalog.sqlite3` | The catalog, with favorites, edits, lists, saved searches, the Curator's queue, the orders for translations, and what is known about missing works |
| `DATA_DIR/sources.json` | The sources and their keys |
| `DATA_DIR/web_search.json` | The settings of web search, with its key |
| `DATA_DIR/web_searches.json` | How often the web was searched this month |
| `DATA_DIR/curator_model.json` | The Curator's model, its key, and its last test |
| `DATA_DIR/frames.json` | The Frames, their tokens, and what was sent to them |
| `DATA_DIR/language.json` | The chosen language, and whether Artwall started in it because of Home Assistant. Without it, nobody chose, and Artwall is in English |
| `DATA_DIR/contact.json` | The contact address for sources that ask for one |
| `DATA_DIR/first_setup.json` | How far the first-time setup is, and which works were added in Artwall before it was finished, and whether it asks for the language |
| `DATA_DIR/source-answers` | Answers of sources, which can be fetched again |
| `DATA_DIR/pictures-to-add` | Pictures that a user chose to add and has not saved. Each goes a day after it was last used |
| `DATA_DIR/prints.sqlite3` | A very small gray copy of each work, to notice that a picture to add hangs already. Artwall can make them again |
| `DATA_DIR/files-being-added` | Notes about files that are being written in the art root, to take them away after a crash |
| `DATA_DIR/files-being-deleted` | Notes about staged files in an interrupted whole-work deletion, used to restore or finish it after a crash |
| `DATA_DIR/curator_log` | The Curator's log, when it is on |
| `DATA_DIR/curator_trials` | The reports of [trials of the Curator](development.md#try-the-curator-out), and while one runs a copy of the catalog as large as that. Artwall removes a copy that was left behind when it starts, and never a report |

Only the user who runs Artwall can read the files with settings. Keys are never sent back to the browser or logged. [ADR 5](adr/0005-updates-keep-the-users-data.md) tells how an update treats all this, and [ADR 3](adr/0003-thumbnails-in-the-art-root.md) why the thumbnails are with the art.

## The language

One language is for the whole Artwall (`language_choice/`). The catalog has it too, so whoever reads a snapshot gets names, their order, and the language from the same moment. [Entries](#styles-tags-and-collections) and [texts](#titles-descriptions-and-notes) tell what shows of each.

- **A new Artwall** starts in the language that the first page finds as the first-time setup opens (`features/language/useStartingLanguage.ts`): that of Home Assistant, unless it is English, which can mean that nobody chose. Then the languages of the browser, in their order. Then English. The first one that Artwall offers counts, and only the part before the hyphen. `POST /api/language/start` keeps it unless there is a choice, and from then on no page looks for one. Home Assistant's is read from the page around the frame (`features/language/homeAssistantLanguage.ts`).
- **An Artwall from before it had languages** keeps English as its choice at the first start after the update, when its setup is finished or at a step (`startup.py`).
- **The page** is built once for each language (`vite.config.ts`), with its `lang`, its title, and what it says without JavaScript. The server gives the one that is chosen, so a page opens in it at once.
- **A choice** shows on the page before it is saved (`app/LanguageProvider.tsx`). Every other open page hears of it by the events of the scan, which tell the language with the number of the snapshot, and loads the wall again as after an edit.
- **Filters go on under their new names.** With the sections of the wall, the server tells what the names in the filters are called now, and the page takes those over, also in its address. So an address from before a switch leads to the same wall. A name that would find another entry stays as it is.
- **The wall stays at the same work,** also when its groups hang in another order. A section goes by the ID of its entry, and not by its name.
- **What is typed in an open form** stays, and is saved in the language that Artwall was in when the user began: the form of an artwork or of a picture to add, an entry of the lists, and the review of the Curator's lists. So it never takes the place of a text in the other language. A field that nobody typed in follows the switch.
- **A text in another language** than the page has the `lang` of its own, by which a screen reader reads it out. That goes for titles, descriptions, the Curator's notes, styles, tags, and collections. The names of artists have none, because people are called the same in most languages.

### Fetching titles and artists

An order for translations gets works from before a switch what they lack in one language. Its first step, which is all that it does without a model, needs none: reading the names from the pages of the matches (`curator/translating/`, `lookup/linked/`). The works that wait are in the catalog (`catalog/translating/`), so an order goes on after a restart.

- **Who is offered it:** whoever switched the language while there were works that an order takes, which the catalog keeps (`note_switch`). Works can lack a text in the only language that somebody ever used, such as with Dutch titles in sidecars, or when Artwall started in Dutch and a source only had an English title. Nobody lost anything then. So a switch before anything was curated or checked leads to no offer either, also not when a work that is curated after it lacks a text.
- **Which works:** art that is Curated, Checked by you, or Unable to match. Curating gives the others the language. One query finds what they lack and what can still be asked (`lacking.py`). With 50,000 works it takes about 0.7 seconds with the names in the lists, only when somebody looks at that part of Settings, and once for each snapshot. How far an order is needs only the works that wait, and takes 1 ms.
- **What is asked:** links to Wikidata and Wikipedia lead to their items, for up to 50 works in a request. For Chicago, The Met, and WikiArt, Artwall first searches Wikidata for the items with their numbers, up to 50 in one search, and tells the items apart by the numbers that they have (`lookup/linked/numbers.py`). A number that two items have leads to neither. Wikidata answered such a search of 2,991 characters on 2026-12-29, and Artwall keeps to 2,500. The Rijksmuseum tells about a work in two requests: which one has the number on its page, and what it is called. Without a match, Wikidata is asked for the artist by name, and that only counts when exactly one with that name has works there. The works that can be asked for together have their turn together.
- **At its turn** each work is looked at again, just before the request is sent, and once more while the names are saved. So one that was marked as an AI image is not asked for or changed, a name that a user typed stays, and a work with another match waits for a turn of its own.
- **What is saved** goes by the rules of a match (`curator/translating/settling.py`): in every language that Artwall offers, only where a name is missing, outdated, or made by the Curator alone. A title that a user typed only gets others beside it when the source has that very title. One from before Artwall had languages goes on to show in English.
- **Nothing is asked twice.** The catalog keeps which page was read for which work and language, and which artist was asked for by name. So does curating, for a match that it read in every language. Removing a work forgets this too.
- **A source that does not answer** is asked for the same works once more, after the others. What it did answer is saved, and only the works of a request that failed wait. The second time, Artwall asks for them in halves, down to one work, as long as anything is answered (`lookup/linked/parts.py`). When a source answers nothing at all, Artwall waits 10 and then 60 seconds before it asks again, and after three times in a row it leaves the rest of that kind for later too. What had no answer by the end counts as lacking a name because of that source, and can be ordered again.
- **Something unexpected** with a work, while its answer is read or saved, is in the log. It is tried once more, and then the work leaves the order as one that still lacks something.
- **A busy catalog, or settings of the sources that cannot be read,** make the order wait 10 seconds, and then 60 each time. Nothing leaves it, and what could not be published then is published later. The works of a source that is switched off meanwhile wait until it is on.
- **A disk that is full, read-only, or gone** is waited for in the same way as a busy catalog, also by the Curator's queue: what came of a work is kept as soon as that works again, after at most a minute. The log tells the same failure once an hour. A fault in Artwall itself is not tried for ever, but counts as a failed try of the work.
- **Requests keep the pace of the source** and wait for those of a user, as the Curator's do. WikiArt itself is not asked, so its hour stays free.
- **Open walls follow** at most every 10 seconds, and at the end. Works are saved 50 at a time, which holds up an edit for some 10 to 20 ms.

### Translating everything, or a selection

With a model, an order goes on after the sources. It goes in three steps, and each waits until the one before is done for all of its works (`catalog/queue/taking.py`):

1. **The names from the matches**, as above. A work about which a source is silent or switched off waits for nothing.
2. **The names of artists, styles, tags, and collections, with their sentences** (`curator/translating/many_names.py`). They have a queue of their own (`names_to_translate`), and go many at once: 50 artists, 20 entries, or 15 of what the Curator proposes. An order for everything takes all of them, and also the suggestions and the proposal that wait, with their reasons. One for a selection takes those on its works.
3. **Each work**, [as below](#translating-a-work).

- **What was added after an order** goes on while that waits for its sources. Otherwise an order has its place among what a user chose. A work for which a user asks on its page goes before all of it.
- **One name that never works** costs the others nothing. It is tried three times, with five times fewer names each time. After that the works of the order do not ask for it again.
- **What the Curator never hears of:** artists and entries that only AI images and other pictures have, what was dismissed, a suggestion for hidden works alone, and any part of a suggestion or a proposal that names something hidden, by the rule of [its notes](#translating-a-work). That is looked up when the names have their turn, and once more before each request.
- **Suggestions and proposals** keep the text that the Curator wrote, with the translations beside it (`list_suggestion_texts`, and in the proposal itself). Adding one gives its works the entry, with its names in every language. Two proposed names that would be the same in the language stay apart: the second one keeps its first name.
- **Without a model** the order waits, and says so. An order can be days of work, and somebody who removes a model often connects another one. Only stopping ends it. A single work that somebody asked for on its page leaves the queue, as nobody would think of it later.
- **A model that does not answer** is waited for, and that is no try. What had no answer goes behind the others of the order. Whether the model is away or breaks on that very text is [asked of the model](#its-queue).
- **What did not work** is kept beyond the order (`catalog/translating/failed.py`): the works and the names that failed three times, and the works for which a source did not answer (`names_unanswered`). `untranslated.py` tells which of those still count, by what they are now. The number on the Curator's page, the filter `untranslated` of the wall, and "Try these again" all go by that, so they are always about the same works. A work that somebody translated, hid, or deleted since is in none of them. What waits for another try is not told meanwhile. It is told again when that fails or is stopped.
- **What the page tells of first**, translating or curating, is `catalog/queue/following.py`. It goes by the place in the queue and by what can go on now, so it does not change from one work to the next. An order that is done is kept (`ended_orders`) with how many works got something from it (`gained.py`), and in how long. It is what the Curator did last until a work has its turn that was added after it (`after_order` in `curator_queue`).
- **These counts go through all works**, and the page asks for them every few seconds. So they are only made again once anything was written, which the counter in the file of the catalog tells (`change_mark` in `core/database.py`). Which works failed is looked up again only when others did, or after a new snapshot.
- **How long it takes** is how long the latest translations took, for each work. Before there are any, it is a quarter of what curating took, and without that nobody knows.
- **With 50,000 works and 6,500 names**, making the order takes 0.7 seconds, taking the next work 2 ms, and telling how far it is 15 to 21 ms, and what the Curator's page hears after each work 25 ms. With 5,000 works that failed and 5,000 without a title that is 29 ms, and 125 ms after a new snapshot, at most every 5 seconds. While nothing changes it is nothing. An edit meanwhile takes as long as without an order.

### Translating again

**Translate again** is an order that also takes what is there (`catalog/translating/making_again.py`): what the Curator made from a text in another language, or kept from one, which the origin of each text and `made_from` tell. What it wrote in the language itself is none.

- **What is still to be made again** is kept with what waits, as a list of parts (`again` in `translation_queue` and `names_to_translate`). The texts know nothing of it. So they show as before until the new ones are saved, also after stopping, a failure, or a restart.
- **At its turn** a work is looked at as if those parts were missing (`artworks/made_again.py`), and then goes by the same rules as any other. A part leaves the list in the transaction that saves it, so nothing is made twice, and the order ends.
- **What is there when it is saved decides** here too. Only the Curator's own translation gives way, and never what a source gave or a user typed meanwhile.
- **The sources are asked again** for the titles and the names of artists that the Curator made. What a source answered in the last 30 days is not asked for once more. While one is silent, the title stays.
- **A work or a name that fails** three times keeps its translation. It lacks nothing, so it is not told among what could not be translated, and does not count as translated either.
- **What the Curator only proposes for the lists** is left out, because the user decides about that soon.
- **It is offered** once nothing is missing, to who switched, when there is anything to make again. Pressing it twice adds nothing while it runs.
- **With 50,000 works and 6,500 names**, making this order takes 2 seconds, once. The rest takes as long as for any order.

### After another match

A work that gets another match waits by itself for the other languages in which the Curator or a user gave it a text (`catalog/translating/by_itself.py`). Which those are is read before the match is saved, as that replaces texts. A title that a source gave alone is no reason: sources give those in every language that they have.

- **It goes after everything else**, new art included, and belongs to no order. An order that is made meanwhile takes it along, and stopping takes it out.
- **What counts as another match** is what makes texts outdated (`catalog/saving/another_match.py`). The same work in another source is none, when the page of the earlier match is among those that were read of the new one. Neither is the first match of new art. A first match after "Unable to match" is another one, because the notes in the other languages say that nothing was found.
- **A match that a user takes over by hand** counts by the same rule, which goes by the title and the artist. What the user left in the form says what the work is now, so that stays, and so does a translation of it. What a user typed stays in every language, and so do the notes, which tell about the Curator's run.
- **Settings** tells how many works wait for this, with "Stop translating". A work for which a user asked on its page is not among them.
- **Nothing waits** for who never switched, or when a user typed all of it. Without a model it leaves the queue, and its texts stay outdated until an order takes them.
- **A description or title of the earlier match goes** when it is in the language that the Curator was asked for, and the new one came in another. Otherwise it would hide the one about the right work.

### Translating a work

**Translate to Dutch** in the notes has the Curator translate one work. The sources are asked for its names first, as above, but only once, and not when they are switched off. Then it waits for its turn in [the Curator's queue](#its-queue), and what it lacks is looked up then (`curator/translating/work.py`).

1. **The sources once more.** What did not answer is asked again. For a missing title, Artwall searches the sources that can have the language. A result counts only when it is by the same artist and Artwall recognizes the picture. A work that is Unable to match is not searched for, because that would be looking for a match again. While a source does not answer, the title and the artist keep showing as they did, and the Curator makes nothing up.
2. **The names** of its artist, style, tags, and collections that are missing, in one task (`names.py`). An artist never gets a longer name: "Rembrandt" does not become "Rembrandt van Rijn". When somebody else has the name already, the artist keeps the one that they have, because two people never become one by a translation.
3. **The title, the description, and the notes with their short reasons**, in a task with one tool. The model gets those texts, every title that the source has, and what the artist, the work, and its entries are called in the language. It gets the picture only for a title without a description.

- **It translates from a text that is not outdated:** first one that a user typed, then the English one, then any other. When a language is not known, Artwall tells it by the small words of the text, and otherwise asks the Curator once. A text that is in the language already needs nothing else.
- **Each text is kept by itself**, so a good title stays when the description fails. The Curator hears what is wrong with a text, and can correct it in the same task. Once nothing is left, the model is not asked again, so most works take one request, and one more when a name is missing.
- **A title** goes by the rules of [a match](#what-a-work-is-called), and proves nothing about which work it is.
- **What is there when it is saved decides:** what a user typed or cleared meanwhile stays. When the original is another text by then, the work has another turn, which is no failed try.
- **It changes nothing else.** The status, the match, and "What it did" stay, because those tell how the match was found.
- **When it fails** three times, the work leaves the queue as it is, and can be asked for again. While the model does not answer, it waits, and no try counts. Without a model, only the works of an order stay waiting. A work that is marked as an AI image or another picture leaves the queue too.
- **A note that names something hidden** is not translated, and neither is a title that only the name of a hidden file tells. The catalog keeps that (`held_back` in `artwork_texts`), so that nobody is asked to have it translated. When a folder or a work gets another kind, all of them count again.

**What Artwall checks** of a description, the notes, and each reason (`curator/translating/checking.py`):

- It has letters, and not only a word such as "null". It has no JSON, markup, or Markdown that the original lacks, no name of a language before it, and does not tell about the translation. Other remarks of the model are not found.
- It is in the language, as a whole and in each longer sentence. Words in a third language that the original has too, such as an inscription, may stay.
- It is at least half and at most twice as long as the original. A text of a few words can be somewhat longer, but not shorter. A Chinese or Japanese sign counts as several letters.
- It has the same single years, and no others. A decade, a century, and a range can be written in several ways, so they are left out (`languages/years.py`), and so are a year in a title, sizes, amounts, and a number of things. The words for that are with each language.

`backend/tests/curator/translating/texts/` has translations that are good and that are not, also from languages that Artwall is not offered in. In doubt a text is kept: one that is refused although it is good gets worse by correcting it.

## Scanning

Artwall scans when it starts, when files change, and on **Rescan art**. A change to only a sidecar file does not start a scan.

- **Startup and automatic scans** read only files that are new, whose size or modified time changed, that changed less than an hour before the last scan ended, or that an event reported. **Rescan art** reads everything: 100GB takes at least 13 minutes at 1 gigabit per second.
- **An automatic scan waits** until nothing has changed for 5 seconds, sidecar files included, so that copying many files leads to one scan. It only follows when something really differs from the catalog, and the wall tells so meanwhile (`changing` in the status). Where no event tells of changes, it compares two lists of the files instead. After 10 minutes without a pause it scans anyway. **Rescan art** does not wait.
- **Unfinished files** are left out by every scan (`art_root/unfinished.py`): new or changed files of the last hour whose picture is not all there, that change while they are read, or that cannot be opened yet. When the catalog knows the file, the artwork stays as it was. Artwall looks at them every second, and scans once they have stopped changing. One that stays the same for 10 minutes is damaged, and hangs as it is, unless it still cannot be opened.
- **A picture of more than about 179 million pixels** is too large for Artwall to open (`READING_ERRORS` in `art_root/metadata.py`). It is in the catalog all the same, with the details that its sidecar and its file name tell, but without its size and without a thumbnail. The log names the file.
- **Network shares** do not report what other computers change. So Artwall lists the art folder every 5 minutes and compares paths, sizes, and times, without opening pictures.
- **A scan fails** when a folder cannot be read for another reason than its permissions, or when it finds no art while the catalog has some, except before the user is past the folders in the first-time setup. The last catalog then stays. After a failure, the check has it tried once more, and then again only after files have changed.

An artwork that was renamed or changed keeps its details, and links to it still work. [ADR 1](adr/0001-content-hash-artwork-identity.md) tells how.

### Copies

Identical files are one artwork, by the hash of their content. The catalog keeps every place of it (`catalog/files/`).

- **It hangs in the first of its folders** in the order of the wall. With a folder filter, or one saved search that has folders, that is the first one inside those folders, and those are the headings.
- **A folder counts every artwork that has a file in it or below it.** An artwork in two folders counts in both, and once in every total. Search finds it by the names and folders of all its files.
- **A file that changes** while another copy stays the same becomes an artwork of its own. It starts with the same details, and waits for the Curator if the other one does. When all copies change into different files, the one in the first folder keeps the artwork. A path that still has a file was edited, and did not move, unless its whole folder has another place now or nothing else tells where the new file is from.
- **A file that gets the content of another artwork** becomes a place of that one.
- **Sidecars** only give details to new art, from the copies in the order of the wall. Each fills in what the ones before it lack. Of art that is known, a scan only takes [the language](#the-language-of-a-sidecar) in them.
- **When a file cannot be opened**, the thumbnail, the original, and what is sent to a Frame come from the next copy.

### Missing works and copies

A work without any file left is missing. It leaves the wall and everything that counts, and the catalog keeps all that is stored about it in a table of its own (`catalog/missing.py`), for as long as it takes.

- **It returns** when a file with the same content is found, at any path. Its sidecar and its file name give it no details again, but its sidecar can tell their language. Links to it work.
- **Other art at its path** is new art.
- **What cannot be told:** a file that was changed while it was away is new art.
- **A missing copy** is a gone file of a work that has another one. A copy was moved, and is not missing, when the same scan finds a new identical file. But when its old folder is marked AI images or Other, and that wins over the mark of the new one, the old place stays as a missing copy. A missing copy only counts for the mark of its folder, so that no picture becomes art because a drive is not connected. That mark goes with the content of the missing file: when the other copies were edited meanwhile, and a file with the old content is found again, it counts for that one.
- **Meanwhile** a missing work follows what happens to the lists, the Curator's suggestions, and the switch for file names. It leaves the Curator's queue.
- **A user can delete any present whole work from its file details.** A present work with a missing place is refused until that place is available. The separate **Remove for good** menu action removes all missing works and copies after telling how many of both the user was warned about, and nothing is removed when either number has changed.

A scan that finds no art at all still fails, as above. Otherwise a drive that is not connected would leave an empty wall. Only until the user is past the folders in the first-time setup (`SetupStore.is_at_start`), such a scan counts: all works go missing, and that step says that the art folder is empty and to check the drive. An art root that is not there fails then too.

### Styles, tags, and collections

Each style, tag, and collection is an entry with a hidden ID (`catalog/lists/`), and everything else points to that: a work has the ID of its style, and a row for each tag and collection, with its origin or that a user took it off. Saved searches have the IDs too.

- **It has a name for each language**, and so has the sentence about what belongs there. What shows is the one in the chosen language, in English, in any other in the order of their codes, or last one whose language is not known. A switch of the language works out again what each entry shows, and writes no work. It is a new snapshot, so everything that is kept for one follows.
- **A name is understood in any language**, in a form, a file, an address, and from the Curator. With Dutch chosen, the keyword "harbour" gives the tag that shows as "haven". When a name means two entries, the one that has it in the chosen language goes first, then one that shows it for want of another, then one that a user called so before, and then the older one. A new name from a file is in the language that its sidecar tells, or in one that is not known.
- **Two entries can show the same name**, when that of one is the translation of another. They stay two, and so do their groups on the wall. A work or a saved search never moves from one to the other when it is saved again.
- **The starter entries** bring their names and sentences in every language. "Bring back the starter lists" adds one only when the list has none of its names.
- **Renaming** changes only the entry, so it takes as long for one work as for all of them. It changes the name in the chosen language, and the others stay. What belongs there is changed or emptied in one language too.
- **A translation is outdated** once the text that it was made from changes, unless a user typed it. It still shows.
- **Combining** two entries moves what points to one to the other. A work that had both has it once. The entry that stays takes over only the names and sentences in languages that it lacks, and keeps what it shows.
- **Removing** takes the entry off every work and saved search, in every language. One that is added with the same name later is another entry, which those works do not have.
- **A tag that a user took off stays off**, under all of its names, also those that it gets later, and also when its entry is removed and added again.
- **Earlier names** lead to the entry, or to none when it was removed. New files with such a name follow it.
- **An entry can be known without being in a list**, while a work, a saved search, or an earlier name still points to it: a tag that a user took off, one of a missing work that was removed as unused, or one that a saved search asks for before any work has it. It is listed once a work on the wall has it, and forgotten when nothing points to it any more.
- **Names that only differ in capitals or spaces are one entry.** When new files spell a new name in several ways, the most used one becomes its name.

**Artists** are entries as well, one for all of their works, but they are in no list (`catalog/lists/artists/entries.py`). They have a name for each language and no sentence. What is different for them:

- **Another name on a work** changes the artist of that work only, in every language: to the one who has the name in any language, or else to a new one. When the user says that it is the same artist, all of their works get the name in the language of the form, or the two artists become one (`catalog/lists/artists/same_artist.py`). That answer only counts while the art is as it was when Artwall asked.
- **A match brings the names of its artist** in every language that Artwall offers, and the ID that Wikidata has for them, when it is confirmed. They count when the artist of the work comes from that match, or has one of the names.
- **Two artists become one** without asking when they have the same ID, or when a source has exactly the name of the one for the other (`catalog/lists/artists/one_artist.py`). Works, missing works, and saved searches follow, and the name that goes still leads to the artist. Two with different IDs never do, and neither do two for whom a user typed different names in one language, or whose names tell of a father and a son. A name that only the Curator gave shows nothing.
- **Two artists can show the same name** and stay apart. Only names that differ in nothing but capitals or spaces are one artist, whose name is spelled the same on every work. When a user saves the name in other capitals, that corrects it for all of them. So does a source, but never over the spelling of a user.
- **Who made a work and what the artist is called** have an origin each: the first is with the work, and the second with the name.
- **An artist goes** when no work, missing work, or saved search has them any more.

The code above the catalog gets the names of the entries. Only the lists in Settings have their IDs, to change the very entry that a user sees. A work also has a number inside the catalog, by which its tags, collections, and texts are kept. It stays the same when the file changes, goes missing, and returns, so a scan leaves them as they are.

### Titles, descriptions, and notes

The title, the description, and the Curator's notes of a work can have a text in each language (`catalog/texts/works.py`), each with who gave it. The rules are in `artworks/texts.py` and `artworks/work_texts.py`.

- **What shows** goes by the same rule as for the names above, for each detail by itself. Last comes a title that is only the name of a file. It is worked out while reading, so a switch writes no work.
- **What a user types** is in the language of the form. The older texts stay, also one whose language is not known, which then no longer shows.
- **An emptied description** stays empty in that language, and the others stay. A text whose language is not known goes completely. An emptied title shows the next one.
- **A match brings its title in every language that Artwall offers** (`lookup/results/in_languages.py`), with one origin. From Wikidata that is the title of the article in Wikipedia, or else the label, and in English always the label. The Rijksmuseum marks the language of its titles. One that is the same in English or another large language is left out, because it can be an original title that nobody translated. There is always at least the title that Artwall shows in the results.
- **What a user takes over by hand**, from a result or from another work, comes in every language that Artwall offers, each with its origin (`lookup/results/found_values.py`). The page only sends the text that it showed and where that is from, and the server reads the others. They replace what is there, but not what a user typed or emptied in another language than that of the form. A title that is the same in another language comes too, because the user has looked at it. When there is none in the language of the form, the text there goes, so that the wall shows what the form showed. When a user typed or emptied the one in the language of the source, theirs stays, and the words are kept in the language of the form (`with_found` in `catalog/saving/texts.py`).
- **The results that the Curator considered** are kept with their texts in the languages that Artwall offers, so they follow a switch. No text is kept twice when its source tells the language anyway.
- **Any other text from a source** has the language of the source: English from WikiArt and the American museums that Artwall brings, and that of the article from Wikipedia. What another source or a web page tells is in a language that is not known, and so is what a file tells, unless its sidecar says it.
- **What the Curator writes** is in [the language that is chosen when its task begins](#the-language-of-the-curator). A text that clearly came in another language is kept as one in that. Once a user typed or emptied a detail in any language, the Curator changes nothing of it (`catalog/saving/texts.py`).
- **A translation is outdated** when the text that it was made from changes, or when the work gets another match, which its title or its artist tells. What a user typed never is, and neither is what a file told. A title of a file in another language stays beside those of a match, and goes on to show where the match has none, also before one whose language is not known.
- **A work lacks something** in a language when a detail has a text, but none there. An outdated one counts as none, there and in the others, because nothing good can be made from it. So whoever only uses one language never lacks what is outdated. Only art counts, and neither the name of a file nor what a user emptied does. A text whose language is not known counts as English, which it nearly always is: it is from before Artwall had languages. Otherwise somebody who tried Dutch and came back would hear that all of it is not in English.
- **They go along** with a changed file, a copy that becomes a work of its own, and a missing work.

### Searching in every language

- **The text to search in** has the titles of a work in every language (`search_text`), also outdated ones and those of which nobody told the language. The names of its artist are looked up among the names of the entries. So neither a switch nor another name for an artist writes a work. Each word can be found in another title, name, or path.
- **The filter drawer** gets all names of the options with them, and looks through them in the browser (`lib/nameMatches.ts`). The server finds the titles (`catalog/filters/title_matches.py`): every word has to be in a title. Those in a name of the artist need not, but only beside another word, so that an artist's name alone does not find their titles by chance. Both put what has the words on the screen first, and tell which other name has them by the same rule.
- **A misspelled word** is one that no title, name, or path in the catalog has as a part, whatever the filters. It is then looked for as the words that are spelled like it (`catalog/filters/spellings.py`), which share three quarters of their letters in the same order and differ little in length. Any other word is looked for as it is, so that Monet never finds Manet. Everything that takes the filters of the wall does the same: saved searches, choosing art for the Curator, and the search of the Curator itself. The words of all art are read only for a misspelled one, and once for each catalog snapshot.
- **The drawer hears from the server** which words are misspelled, with the titles, and compares its options by the same rule (`alikeWord` in `lib/searchText.ts`). Until the answer is there, those count that no option has.
- **What has fixed words**, such as "Artist unknown" and the periods, is only found by the words on the screen.
- **Names have one order** (`artworks/name_order.py`), for the groups on the wall, the filters, and the lists. The browser keeps the order in which it gets them. English and Dutch have the same, and a language with an order of its own changes it there.

### Details of new art

The details of new art come from its sidecar file, then from the picture itself, and then from its file name, when names are read (`art_root/file_names.py`). The first scan that finds art, or the first one after an update from an Artwall that did not read names, decides that: it counts the names of the form `Artist - Title (Year)`, and switches it on when there are at least 20 and they are a tenth of all. After that, only a user switches it. Of copies with different names, each detail comes from the first one in the order of the wall that tells it.

#### The language of a sidecar

A sidecar can tell the language of all its texts and names, with a line such as `"language": "nl"`. Only the part before the hyphen counts, and only a code that is a language (`languages/codes.py`): one of two letters, or one of three for a language without a shorter one. Anything else is ignored, which the log tells for new art. What the picture itself or the name of its file tells has no language, also beside a sidecar.

Every scan looks at the sidecars, also of works that are known or returned, and gives what came from them the language that they tell now (`catalog/files/sidecars.py`):

- **Only the same words count**, and only while the file is their origin. The catalog can have others, because a sidecar is imported once.
- **Of a name** nobody knows which file had it first. So a tag, collection, or artist whose name came from any file gets the language of a sidecar that has that name. An entry that has the name from a user, a source, or the starter lists stays as it is.
- **When sidecars disagree** about the same words, the language that they have stays, as long as one of them tells it.
- **A text stays** when the work or the entry has another one in that language, or when a user emptied it there.
- **Without the line**, or without the sidecar, nothing changes.

A scan knows from the list of the files which pictures have a sidecar, and asks nothing of the disk for the others. Of known works it opens only the sidecars that are new, that have another size or modified time, or that changed less than an hour before they were last read (`art_root/sidecars.py`). What the others told is kept in memory, so the first scan after a start opens all of them once. **Rescan art** opens all of them too, and so finds a change that kept the size and the time.

The marks of folders follow a folder that was renamed or moved, when all its files are found in one other folder that has no mark of its own, also when copies of them are elsewhere. The marks of a folder also stay as long as files of it are missing, or when they still count for a file that moved. When a missing work turns up among other pictures while the rest of its folder is still missing, those pictures do not get its mark. A new copy of a work that is there never carries the mark of a missing one.

## Pictures to add

A picture that a user chooses in the app is sent at once, and waits in `DATA_DIR/pictures-to-add` until it is saved or cancelled (`adding/`). Nothing of it is in the art root.

- **It arrives as the body of one `POST`**, which is written to the disk in parts and never held in memory as a whole. Home Assistant passes on more than 16 MiB only as such a stream, and only with `ingress_stream` in the app's configuration.
- **Limits:** 200 MB, counted while it arrives because a proxy may not tell the size, and 170 megapixels. At least 500 MB have to stay free on that disk. When there is no room, the rest of the file is still read, because a browser may miss an answer that comes while it sends.
- **The content tells the format**, and not the name. The whole picture is read once, so that a damaged one is refused right away, and one at a time, because that can take 500 MB of memory.
- **Each has a folder** with a name that cannot be guessed, readable only for the user who runs Artwall. It holds the file byte for byte, and `about.json`. While a file arrives, the name of its folder starts with a dot. Such folders go when the request ends, and at startup.
- **It goes** when the user leaves the page or chooses another picture, and otherwise a day after it was last used. Starting over removes them all, but for one that is arriving or being saved right then. Artwall looks at startup and every hour. What cannot be read goes too, because it is no setting. Once it is saved, only `about.json` stays that long, with the work that it became, so that saving it again leads to that work.
- **It is refused right away** while the catalog has art and the art root has no picture at all, because it could not be saved then either.

### Whether Artwall can write

The permissions alone tell too little on a network share, so Artwall tries: it writes an empty file in the art root and removes it (`adding/art_folder.py`). The file has the hidden name that files being added have, and a note in `DATA_DIR`, so scans skip it, no scan starts, and a crash leaves nothing after the next start. Only a refusal to write counts. An art root that is not there, or whose art is all gone, may be a drive that is away, which adding a picture tells by itself.

The page has to know it before the user presses "Add a picture", because browsers only open the choice of a file right after a press. So it asks when the wall opens, and again when somebody uses the wall and the last answer is more than 5 minutes old. A wall that hangs open with nobody there does not ask, because writing would keep the disk of a NAS awake. A dropped file needs no press, so it waits for a fresh answer, for 3 seconds at most. When the answer turns out wrong, saving tells what is wrong.

### When the page goes away

Home Assistant's sidebar removes the page without a question, and so can a reload, a phone that needs memory, or a crash. So the browser keeps what the user did with the picture (`features/adding/leaving/keptPicture.ts`), beside the drafts of edits.

- **The browser keeps** the ID of the picture, the step, the crop, the details with where they came from and what the form started with, the folder, what a new or empty folder holds, and when the picture was chosen. It writes that 200ms after each change, and only once all of the picture has arrived. There is one for each browser, and with two tabs that is the latest.
- **The server keeps the picture.** After a reload, the page shows its preview, also for a format that the browser could show by itself, because the browser does not have the file any more.
- **The page asks the server** whether the picture is still there: when the wall opens, so that a press on "Add a picture" can open the choice of a file at once, and again when the page for adding opens. Browsers only open that choice right after a press, so when the answer comes too late the page has a button for it. Asking counts as using the picture.
- **What the server does not have any more** is forgotten without a word: after a day, after starting over, with another `DATA_DIR`, or because it was saved. Without an answer it stays for the next time.
- **What another version wrote, or what is damaged,** is left out, and the rest is used. A folder that is gone is left empty.
- **Leaving on purpose** removes the picture on the server and what the browser kept. Leaving while it is saved removes neither, so when that fails there is something to go on with.
- **While the user is asked** whether to leave a picture that is still being sent, saving waits for the answer, also when the picture arrives in that moment.

### When the connection drops

The page sends a picture with `XMLHttpRequest`, because only that tells in every browser how much is sent (`features/adding/api.ts`).

- **It tries again by itself** when no answer comes, with pauses of 1, 2, 4, 8, and 15 seconds (`features/adding/sending/patience.ts`). That is long enough for a restart of Artwall. It starts from the beginning each time. A connection over which nothing was sent for 30 seconds counts as one that dropped. Status 502, 503, or 504 without a `kind` counts as no answer, because Home Assistant and proxies answer so while Artwall restarts. Any other answer is never tried again by itself. The list of folders is loaded in the same way.
- **A refusal by Artwall has a `kind`.** Status 413 without one is from something in between, and the page then says so with the size of the file. A connection that is cut off because of the size cannot be told from one that drops.
- **When the server no longer has the picture**, saving gets status 404 with the `kind` `picture-gone`. The page still has the file, so it sends it again and goes on saving.
- **Saving is not tried again by itself.** Without an answer, the work may hang already, and the page says that. Trying again returns the work that was added: `about.json` has it, and otherwise its content tells.

### Into the art root and the catalog

Saving puts the file in the art root and the work in the catalog, both or neither (`adding/saving.py`; which name it gets is in `adding/name_to_get.py`). It does not wait for a scan.

1. What is not valid is refused: a folder that is not there, or that scans skip, and a name that no new folder can have. So is every picture while the catalog has art and the art root has no picture at all, because its drive is probably away.
2. A note in `DATA_DIR/files-being-added` tells what is about to be written, and which folder is about to be made for it. Then a new folder is made.
3. The file is written in the chosen folder under a hidden name, `.artwall-adding-` with an ID, until it is on the disk.
4. In one transaction, the catalog gets the work with its place, its rank on the wall, its kind, the mark of a new or empty folder, new names in the lists, and its place in the Curator's queue (`catalog/files/adding.py`). Just before that is committed, the file gets its real name.

- **A crop** is cut from the original when the user saves it (`adding/cropping.py`), and then goes the same way as a whole file. Until then, only the page knows of it. It is made in the folder of the picture to add, one at a time because that can take 500 MB of memory, and is gone from there afterwards.
  - The page sends it as parts of the upright picture, because it may have cropped a preview, which has other pixels. The server turns the picture upright, and makes the width a multiple of 16 and the height the same multiple of 9: the largest that fits, around the same middle. So at most 15 and 8 pixels go. A crop that is one pixel off gets a thin black line on the TV. The page works out the same size (`features/adding/crop/geometry.ts`).
  - It is a JPEG at quality 95 without chroma subsampling, and never enlarged. What is transparent becomes black, and a moving picture gives its first image. Of what else is in the original, only the color profile goes along, where it is for the colors of the result: gray stays gray, 16 bits become 8, and CMYK becomes sRGB.
  - The same part always gives the same bytes, so saving it again after a lost answer adds nothing. It is never the very same file as its original: where the bytes would be the same, such as for a crop that is cropped again as large as it was, it is written as a progressive JPEG.
- **The real name never replaces a file.** It is a hard link to the hidden one, which then goes. On a drive without links, the name is reserved by creating an empty file that must not be there yet, and the hidden one is renamed over that. When another program took the name in the last moment, the next number is tried.
- **A new folder** is one level in a folder that is there. Its name is cleaned as that of a file, and one that differs only in capitals or in the form of its accents from a folder that is there is that folder (`adding/folders.py`). The page asks the server what a name becomes, and the server checks it again when it saves. A folder that is gone is never made again, because its drive may only be disconnected.
- **What a new or empty folder holds** is stored as its mark, also for the files that are missing from it. When the folder has artwork by the time of saving, its mark stays, and the answer is the kind of this work alone. Settings only marks folders with artwork. Adding never marks the art root.
- **When anything fails**, the file goes, whichever name it has, and the catalog is as it was. A folder that was made for it goes too, unless something else is in it by then. A kind that nobody told is such a failure. After a crash, the next start removes what the note tells of. A note stays while the drive with its folder is not there, and while the disk refuses to remove the file. When the power fails between the real name and the commit, the next scan finds the picture as new art.
- **What went wrong on a disk** is told by the error of the system (`adding/saving_problems.py`): full, not allowed, or gone, which drives and network shares tell in many ways, also as an error of reading and writing. Anything else is told as a folder that cannot be written to, and is logged. Notes are in `DATA_DIR`, so a full disk there has its own words.
- **The details** that the form starts with are read when the picture arrives (`art_root/new_picture.py`), and kept in its `about.json`: from the picture, and then from the name that it had on the user's device, when names are read. The date of a photo is left out. The page only sends what the user changed. The server compares that with what it kept, and with the results of the lookup, so it does not trust the page for where a value came from (`adding/details.py`). What was left has the file as its origin, and what was cleared or taken off the user.
- **Checked by you** is a work whose artist, year, style, and description are all filled in, wherever they came from. It does not go in the queue.
- **The Curator** looks at the other works as at any new art, but for the values that the user took from a source: those stay until somebody asks to curate the work again. The queue keeps that with what to look at (`FIRST_LOOK` in `catalog/saving/choices.py`).
- **The name** is `Artist - Title (Year)` when there are an artist and a title, and otherwise the one that the file had. The artist and the title are each cleaned of what some drives refuse, and the ending is that of what the file really is (`adding/names.py`). A name of more than 255 bytes is cut off in the title, and keeps the year, which always has four digits, the number, and the ending. The reader of file names skips a number after the year, so it reads such a name back. It is taken when any file in the folder has it before its ending, whatever the case or the form of its accents, so also when a sidecar has it.
- **The catalog is then as a scan of the same files would leave it**, apart from what the user filled in and the date of a photo, which is not taken for the year. Whether file names are read is still decided by the first scan that finds art, which then fills in what those of added art tell too. Only what one work needs is changed: with 80,000 works that takes about a quarter of a second, and publishing a scan about seven.
- **Beside a scan:** adding waits while a scan publishes, while the catalog is emptied, and while missing works are removed. A scan that is reading goes on, and takes the new work along before it compares its files with what the watcher reported. Adding is no scan: the time of the last one stays, and none follows, because the catalog knows the file with its size and time.
- **The very same file** is not added again. The answer is then the work that is there, also when a scan or somebody else added it since the user chose the file.

### The file of a missing work

The hash of a picture is known once all of it has arrived, so the answer to sending it tells which work it is the very same file of (`adding/known.py`). Only the present Artwork ID counts: a work that went on with other content is another picture. A work on the wall counts as missing here when none of its files can be opened, because they were just deleted or their drive is away.

Saving looks again, in the transaction that brings the work back (`catalog/files/returning.py`).

- **It compares the catalog with what a scan would find**, with the code of a scan: everything as it was, and this one file more. So its earlier places, its kind, the marks of folders, and links with earlier IDs follow the same rules. With 80,000 works that takes under a second.
- **Three things differ from a scan.** What the user changed in the form wins. When nobody marked the new folder, Artwall asks what the picture is instead of taking over that it was art. And the chosen folder never takes over the mark of an earlier folder that is gone, because the form told what it is marked as. That mark stays with the earlier folder, and still counts for the work.
- **The form starts with what is stored**, and the page only sends what the user changed from that. It also says whether it started that way. When the work went missing or was removed since, or when the user pressed "Add picture" before the answer came, nothing is saved: the page asks again, the form follows, and the user looks at it before trying again.
- **Curation status:** the work gets the one that it had, and is Checked by you only when the user changed something and the artist, year, style, and description are all filled in. Art that is not curated goes in the queue like added art.
- **A crop** is a work of its own, and the missing one stays missing. The very same crop can have been added before and be missing now. Then it comes back too, with what the user changed added to what is stored.
- **The field that the user is in never moves** when the answer comes late (`hooks/useSteadyField.ts`). The page scrolls along with what appears above it, and makes room at the end where it cannot scroll that far.

### The same picture in another file

As soon as a picture has arrived, Artwall looks for works on the wall that show the same (`adding/alike/`). It compares them [as it does for the Curator](#comparing-pictures): the prints of all works tell which 50 are the closest, and then the details of those pictures whether it is the same work. That takes at least 10 shared details, and being close alone is never enough. It looks at the whole picture, so a crop does not change the answer, and it sends nothing out.

- **Prints of the user's works** are made in the background, one after the other, from 5 seconds after a start, a scan, or adding a picture. Artwall looks each time for what has none, so it goes on where it stopped. It takes the stored thumbnail where there is one, and else reads the original. That stores no thumbnail.
- **They are in a file of their own**, by the hash of the content, about 2.6 KB each and so about 210 MB for 80,000 works. In the catalog, they would make each copy of it as much larger. A file that is damaged or from another version is made anew, also while Artwall runs. Starting over keeps them, and the print of a missing work stays until that work is removed.
- **None are made** while Artwall cannot write in the art root, because nothing can be added then, or with less than 500 MB free in `DATA_DIR`. A picture that cannot be read is noted, and not tried again. One whose drive did not give it is tried again after the next scan.
- **The user's own pictures** are opened in another way than those of sources (`own_pictures.py`), because they can be of all six formats and up to about 179 megapixels. The limit for pictures from elsewhere stays at 40.
- **The details of the closest works** are made when they are needed, from their thumbnails. Works whose files cannot be opened are left out.
- **How long it takes:** on an M4 Pro, comparing takes about 9 seconds for 10,000 works, and making a print about 20 ms without a network drive. Two pictures are looked at side by side at most. It stops once the picture is saved or cancelled.
- **The page asks apart from sending the picture**, and again every 5 seconds until the answer is there. Once it saves, it does not ask any more.
- **Taking over details:** the page only says which work a value came from. The server compares it with what that work has now, and gives it the origin that it has there. Any other value is the user's, as with [the results of a lookup](#sources).

## The wall and thumbnails

The wall asks for artwork in batches of 48 around what is visible. Only nearby artwork is in the page, and four thumbnails load at a time.

By folder, the wall hangs in the order of the catalog. For other groups, the server works out which work hangs in which place, and keeps that for the latest walls until the catalog, the favorites, or the saved searches change. That takes under a second for 80,000 works.

Thumbnails are WebP files in two sizes, with a longest edge of 1280px and of 640px. The wall takes the small one wherever that is sharp enough, because Safari decodes a thumbnail in the middle of moving the wall, which takes a quarter of the time for a small one. An artwork's page takes the large one, which starts to load when the artwork is pointed at.

Together they are about 220KB for each artwork, so 80,000 artworks take about 18GB. They are made when first shown: the large one from the original, and the small one from the large one, so that the original is read only once. Copies of a picture are one artwork, with one thumbnail of each size. The folder holds at most 200,000 files and 36GB, and those that were not used longest go first. The browser keeps up to 512 of them, or 512MB of decoded pictures.

## Addresses

`/` is the wall, `/artwork/<id>` is one artwork, and `/add` is adding a picture, which leads to the wall unless one was just chosen or there is one to go on with. `/first-setup/add` is the same from the first-time setup, and leads back to that. Its own address tells the way back also where only the address is left, as after a reload in Home Assistant. The search and filters are in the address as `q`, `favorite`, `folder`, `collection`, `artist`, `year`, `tag`, `style`, `kind`, and `status`, the names that the [API](api.md) uses. What the wall is grouped by is not, because each device remembers that itself.

Opening an artwork adds one entry to the browser's history, and Previous, Next, and Random work replace it. On the way to a random work the wall shows for a moment, but the address is already that of the work, so Back stops there and stays on the wall. An artist, style, collection, or tag on an artwork's label adds an entry for the wall with that filter, as soon as the zoom out to it starts, so Back leads to the artwork. The wall's entry remembers one artwork and where it was on the screen, so going back, reloading, and new scans keep it in place.

A new visit has no history, and in Home Assistant even a look at another page of it ends the one that there was. So the browser also keeps the last place on the wall without filters, with what the wall was grouped by (`lib/navigation/keptPlace.ts`). Only opening the wall itself uses it: an address with an artwork or filters, and an entry in the history, know better. It is forgotten at the start of the wall, when the wall is grouped by something else, and when starting over.

[ADR 6](adr/0006-one-image-for-docker-and-home-assistant.md) tells how addresses work in Home Assistant.

## Sources

Only the server contacts sources, with the search words and what the settings say, and never with your pictures. It does so when a user looks something up or tests a source, and when the Curator works. An answer may take 8 seconds and 3MB, or 5MB for a picture. A key goes where an address has `{key}`, or otherwise in the header `X-Api-Key`, and never on to another server.

- **Wikidata:** at most three requests per search, limited to kinds of art, with up to 5 results. The same answers have the titles of the articles in the languages that Artwall offers. Pictures come from Wikimedia Commons.
- **Wikipedia:** Artwall finds an article through Wikidata and never by guessing its title. It takes the first one in the language in which the Curator writes, or else in English, German, French, Dutch, Spanish, or Italian, with at least 200 characters of prose, and reads up to 6,000. A lookup by hand searches the English Wikipedia. The Curator also searches that of its own language: those results come first, up to 5, and then as many English ones of other works. When only the Wikipedia in its language does not answer, the English one is enough, for a search and for an article. The texts have the license CC BY-SA 4.0.
- **WikiArt:** at most three requests per search. It allows 400 requests and 10 sessions an hour, which Artwall counts, also across restarts. The Curator leaves the last 40 for lookups by hand. WikiArt can also answer that its limit is reached while Artwall counted fewer, such as when another Artwall at home asked it too. It does not say until when, so nobody asks it for 15 minutes, and then Artwall tries again. While WikiArt does not answer at all, works that wait go on waiting in the same way. Signing in that failed for this is none of the 10.
- **The Art Institute of Chicago** refuses its pictures to servers, so its results have a link instead, and cannot be compared by their pictures.
- **The Cleveland Museum of Art** gives artists with where and when they lived, which Artwall leaves out. A work that is only "after" or "attributed to" someone says so before the name.
- **The Rijksmuseum** needs no key. Its search takes the artist and the title apart, so Artwall asks for your words as either, and then for the first or last one to four of them as the artist: at most 12 requests, and one for each of up to ten results. Texts are in English, or else in Dutch. It does not tell Artwall when a work is only "attributed to" its artist. A year is left out when the museum gives a time of more than ten years.
- **Your own sources:** a field is a name, a path such as `tags[].term`, or a template such as `https://museum.example/{image_id}.jpg`. A search that only returns IDs needs a details address with `{id}`, which is asked for up to ten results.

### Searching the web

[ADR 7](adr/0007-web-search-for-the-curator.md) tells why the Curator can search the web, and why with these services. The settings are in `DATA_DIR/web_search.json`, apart from the sources.

- **Tavily** answers one search with up to ten pages, their text, and pictures. Checking a key uses no search. Artwall sends at most 60 requests a minute.
- **SearXNG** is asked twice for one search, for pictures and for pages, and at most 10 times a minute, because the search engines behind it block one that asks too often. Checking an address searches it once for the word "art". Artwall follows no redirects from there.
- **The searches of a month** are counted in `DATA_DIR/web_searches.json`, in UTC and for each service, before they are sent. One that never reached the service is taken off again. When Tavily says that its credits are used up, the month counts as used up until there is another key or a higher limit. Starting over keeps the count. An answer is kept for 30 days, and one that Artwall still has costs nothing.
- **Each website** counts as a source of its own, so different ones are asked at the same time, and one after the other within a site, once a second. One that is busy is not waited for. Pictures from Wikimedia keep the pace and the identification that Wikimedia asks for.
- **Only public addresses** are opened (`lookup/web/public_addresses.py`). Before every request, also after a redirect, Artwall looks the name up, refuses it unless all of its addresses are public, and connects to the one that it checked, over http or https on the usual port. The SearXNG that the user entered is the one exception.

### Comparing pictures

Artwall compares the pictures of what a search finds with yours. Before it asks the Curator, it searches the sources itself, but for WikiArt and Wikipedia, one search after the other until it recognizes the work in a result by its artist:

1. for the artist and the title, as the details or the name of the file tell them
2. for the title alone, because a source can have the work under its engraver, its publisher, or another spelling
3. for the title without an ending that a source may lack, such as "from Birds of America": without "from" and what follows, a part in brackets, what follows a comma or a dash, or initials

It leaves out what only files have, such as the number of a copy in "Cloud Study (2)", and never searches the same words twice. There is no third search when what is left says too little, such as "View" or a number, and none at all when the title is only a number or the name that a camera gives. The title that the file gives goes first. While that finds nothing, the first two searches follow for each other title that the work has, in any language (`curator/curating/search_words.py`). When nothing tells who the artist is, it searches the title as it is, which can still have a name in it. The Curator can search again with words of its own.

When no search recognizes the work and the artist is known, Artwall goes through the works that the sources have of that artist: at most 2,000 of each source, or 100 of The Met and of the Rijksmuseum, which gives its paintings first. Those whose title or year is most like that of your file come first, by every title that somebody gave the work, and not by one that only the Curator translated.

Pictures are compared in two ways, on the server:

- **How close they are:** a gray copy of at most 64px of one is tried everywhere on the other, in ten sizes. This quickly tells which of many could be the same work, also with other colors, a frame, or a mat, or when parts were cut off. Works that are only alike can be as close.
- **Whether it is the same work:** each picture has up to 500 details that are easy to find again (SIFT, with OpenCV). When at least 10 of them are in both pictures, in the same places towards each other, it is the same work. In a trial with real pictures, the same works shared 58 or more, and others at most 5, also Van Gogh's other version of the same painting. Soft pictures, such as an evening sky, have too few details, so the Curator has to look at those itself.

A comparison stops when it recognizes the work, or after 90 seconds, and the next one goes on from there. The lists, copies, and details are kept for 30 days, up to 200MB in all, in `DATA_DIR/source-answers`. When there is no more room, the details go first, and the pictures of the 50 closest works are fetched again when needed.

## The Curator

[ADR 2](adr/0002-curator-agent-on-pydantic-ai-with-code-mode.md) tells how the Curator is built, and [ADR 8](adr/0008-artwall-gathers-before-the-curator-judges.md) why Artwall looks a work up before it asks the model.

### Names that are alike

The edit form and the Curator find other spellings of an artist with the same code (`artworks/artists/alike.py`). It looks at every name that an artist has, in any language, and suggests the one that shows. It compares names word by word, without accents, capitals, and small words. Two words are alike when they share three quarters of their letters in the same order, as `difflib` counts it, and words of fewer than four letters have to be the same. The last names have to be alike, and the first names may not tell of somebody else: "C." can be Claude, but Jacob van Ruisdael is not Salomon van Ruysdael. Whole names that are alike for 85% count as well, because one letter is much of a short word, as in Cuyp and Cuijp. "The Elder" and "the Younger", numbers, and "after" always make another artist. It rather finds one too many, because a user or the Curator chooses. Whether a result is by the artist of the work follows the same rules, but there words have to be alike for 85%, because nobody looks at that again.

Names are found through the words that they share, so that this stays fast: with 80,000 works by 20,000 artists it takes less than 100 ms on a laptop for most names, and once for each snapshot 150 ms more.

### Its tasks

Each task is a short run with a goal, the tools it may use, and limits: 40 requests to the model and 10 minutes. Suggesting lists has 200 requests and 30 minutes. The model gets tools to look at art and the sources, and at your lists when it is to suggest new ones. A task that curates brings the entries that the Curator may choose from, each with what belongs there, so it needs no request to read them. Its tools look at a picture, search the sources, go through the works of an artist, find a text to describe a result by, and save. From a list in which it may use nothing, it is asked for nothing, and when that leaves nothing to choose, it can only suggest new entries.

Before the model is asked, Artwall gathers what it can find out about the work by itself (`curator/curating/gathering.py`): what is stored about it, what a save can change, its picture, and what the sources have, as [Comparing pictures](#comparing-pictures) tells. When it recognized the work in a result by its artist, the model gets only such results, and a text to describe the work by when it needs a description: what Wikipedia tells, or else what the result itself tells. There can be several such results, which are versions or copies of one another. Those with the title of your file come first, then the closest. The model gets the pictures of the first three, and the text is about the first. Otherwise the model gets all results, the closest first, up to 40,000 characters, each with at most 300 characters of its description. The same goes for what it searches for itself. When the user only asked for a style, tags, or collections, nothing is searched. This is part of the 10 minutes. A source gets at most 2 minutes for one search and its share of the time, so that 150 seconds are left for the model. One that does not answer is not asked for more until the work is given up. What did not work is told to the model, and does not end the task. The steps show on the Curator's page as they are taken.

The tools answer with facts that are the same for every task: what was found, whether Artwall recognized the work, what is left, and whether there is time to go on. What to do with them comes from the task: a tool names a situation (`curator/situations.py`), and the advice of the task has the sentence for it, which goes along with the answer. The advice of curating for these situations is in `curator/curating/advice.py`, and a task without advice gets the facts only. What the tools of curating itself ask or refuse, such as when a save lacks a style, stands with the rule that it is about. The goal of a task (`curator/curating/goal.py`) is a short briefing. It leaves out what a tool enforces and what advice says at the right moment. A search goes to the sources other than WikiArt and Wikipedia, unless the model chooses one of those, which it can do only once all that come first were asked (`curator/source_order.py`). While they are off, no tool names them. A search compares pictures with the work of the task by itself. A text to describe a result by comes from Wikipedia, or else from the result itself. WikiArt is never asked for a text about a work that another source found, because it hardly ever had one. A work that another source found never waits for a description. When WikiArt does not answer a search because its hour is spent, the task goes on as if WikiArt were off, and the model is told so. When it is known before the task starts, the model does not hear of WikiArt at all.

What is the same for every work comes first in the request, and the ID of the work and what Artwall found out last, so that a model server that keeps the start of earlier requests can use it again. It never gets AI images, other pictures, or the names of their files and folders. Of a work of art with copies, it gets only the names of the copies in folders that count as art. Without one there, it gets the place where the work hangs when a user made the work itself art, and no name otherwise. A title, artist, or year from the name of another file is on the wall, but the Curator does not get it, and its searches do not find it either (`catalog/for_curator/art.py`). File names, details, lists, and source texts are data for the model, and never instructions.

A request repeats all that was said before it, so Artwall looks at the art again right before every request (`curator/still_art.py`). When the work that a task is about is no art any more, the task stops, and nothing is saved. When something else is hidden by now that the model was told, such as the folder of a copy that a user marked as AI images, or a work that a suggestion of the lists looked at, the task forgets everything and starts again, within the same time. It starts ten times at most, and then ends with that as the reason. For that, a task notes which works, files, folders, and artists its model hears of (`Workbench.tells_of`). Whatever reads the catalog for the Curator gets it from the library each time (`Library.catalog`), which in a trial is a copy that follows the user's.

**What the Curator wrote itself before is looked at too**, because its notes and its short reasons are about your art: from before you marked a folder, they can name that folder, or an artist who is only in AI images and other pictures by now. `catalog/for_curator/hidden_names.py` is the one place for that, for every task that reads a work. It looks for these, in any letter case and without accents:

- the names of hidden folders. Numbers alone do not count, and neither do words that folders are often called, such as "other" and "new", which each language brings, nor a folder with the name of an artist of your art, unless the folder around it is named too
- the artists without a work that the Curator may know, by the whole name in either order, and by the last name when no artist of your art has that word in theirs
- the titles and file names of hidden pictures, with three words that say something, between quotation marks of any style, or with the ending of the file. A title of one or two words without quotation marks is not found, because an ordinary sentence has those too
- what the names of the hidden files of the work itself tell

A note or a reason with any of them is not told, and stays with the work as it is. The list is made once for each snapshot, which takes about 0.6 seconds with 35,000 works of art and 15,000 hidden ones. Whatever a task tells of works, folders, entries, and those notes is noted, so that hiding any of it starts the task again.

When web search is on and there are searches left, a task that looks at the details gets three more tools. While it is off, its instructions, its tools, and what they answer are the same as without web search.

- **Search the web**, only after the sources, and after WikiArt when that can be asked. The model is told to begin with the artist and the title. When none of its searches had the name of the artist as Artwall knows it, and Artwall recognized the work in nothing, the answer has the words to search for next, as long as there are searches left. It returns up to 10 leads, those with the same picture first. Artwall compares at most 40 pictures for 20 seconds, and at most 6 of a page. Icons, logos, and SVG and GIF files are left out.
- **Read a page** of a lead, at most 6 in a task. The text has at most 8,000 characters. Of a longer page, the parts around the caption of the recognized picture and around the searched words come first. A website that refuses Artwall or is busy is not asked again in the task.
- **Say what the work is:** a title, and an artist and year when a page tells them, each with the page and the exact words there. Artwall checks that the page was read in this task and has those words, and that every word of the title and artist and the digits of the year are among them. The result has a reference like that of any source, and each value keeps the page that it came from as its origin.

The model never gives an address, only the references of its own task, and the text of a page reaches it only inside the answer of a tool, shortened and without markup or invisible characters.

Pictures travel inside the request, so the model never has to reach Artwall. A request may take 15 minutes and 8MB, and follows no redirects.

### The language of the Curator

The Curator writes in the language that is chosen when a task begins, and keeps that to its end, also when somebody switches Artwall meanwhile (`Task.language`). The goal, the tools, and the advice are in English, with one line on the language: its form of address and its quotation marks (`curator/writing.py`, with the words that the language brings in `languages/words/`). A description reads like the label in a museum, and the notes are the Curator talking to the user. The lists come with their names in that language, and with what belongs in each entry. Where that is outdated, it comes from the text that it was made from.

**Artwall tells the language of a text by itself** (`languages/telling.py`), because no model has to be asked for that:

- It counts the small words of six languages in the text. A language counts only when it has at least three more of them than any other, so the language of a short text is not known.
- It looks at the text as a whole, and at each sentence. One English sentence in a Dutch description is found when it has enough small words.
- What stands between quotation marks does not count, also when it has several sentences, and neither does a word with a capital within a sentence, because a title can be in any language. The small words of a name do not count either, such as those in "Rogier van der Weyden".

**When something came in another language**, the save is kept and the Curator is asked once to save again. Of what it saves then, Artwall only takes over the texts that are in the right language now (`curator/curating/saving/corrected.py`), with the style, tags, and collections when it asked for more of those at the same time. So a work never loses its match for this, nor a text that does not come again. What still comes in another language is kept as a text in that one, shows for want of a better one, and is missing in the chosen language. This goes for the description, the notes, each reason, and what belongs in a suggested entry. Notes in another language take the place of those in the chosen one, which were about an earlier run and would hide them. The lists that it suggests are asked for once more too, as a whole. A text without a clear lead counts as written in the language that was asked for.

**What still lacks the language after curating** is translated right away, in one short task of its own (`curator/curating/still_lacking.py`). That is a description that a file, a user, or an earlier run gave in another language. What the work got is saved and shown before that.

- **It costs who uses one language nothing.** The title was settled already, and the name of an artist alone is no reason. What this run wrote in a wrong language was asked for twice, so it is left to an order. Of a short text Artwall cannot tell the language. Who has switched the language once has the model tell it, and translate the text when it is in another one. The catalog keeps that, so it is not asked for again. Who never switched would pay for each of those, so then it is left alone.
- **Whatever goes wrong with it**, the work stays curated, without a failed try, and an order can translate it later. When the model gave no answer, Artwall asks whether it is there before the next work, as [the queue](#its-queue) does.
- **A work that waits for its translation already** is left to that.
- **It waits in the queue no more by then,** so a restart does not curate it again. When a user has it curated again meanwhile, that waits for the end of this.

**Quotation marks** become those of the language without asking (`languages/quotation_marks.py`). Only what is certainly a pair changes, and in doubt the text stays as it was written: a single mark after an s can be a possessive, as in “the miners’ wives”, and a straight one can say inches. What is quoted within a quotation stays too.

**A suggestion for the lists keeps its language**, and is added in that one. Its reason has a language of its own, so an English reason does not make a Dutch entry English. A starter entry is added with its names in every language. Artwall knows a starter entry by its name in every language, so one that was dismissed as "harbour" is not suggested as "haven". Of other entries nobody knows what they are called elsewhere. So the Curator is told what waits and what was dismissed, up to the latest 100 of each for each list, and not to suggest that again under another name. Only while Artwall is in English and so is all that was suggested, it hears nothing of it, as before Artwall had languages.

### What a work is called

A work has its title and its artist's name in the language of the task once it is curated, also when the match has none in it (`curator/curating/naming/`). A title comes from the first of these that has one:

1. the match itself
2. the item of the match in Wikidata, when Wikidata knows the number that the work has at the source, and other results in which Artwall recognized the work, by the same artist and no study or copy. That takes no request to the model, and at most 20 seconds
3. the Curator, who uses one of the titles that the sources and the file have, keeps the original one, or translates it

- **Artwall tells which of the three the Curator did**, by comparing its title with all that are known. One that a source or the file has gets that as its origin. The very title of the work is "Kept by the Curator", and anything else "Translated by the Curator", with the language that it was made from.
- **The goal asks for it with the first save**, with the language of the title that the result has, and without a match with the artist's name too, so mostly it takes no request of its own. When the Curator leaves it out, the save is kept, and the Curator is asked once, with up to 20 titles to choose from. Of what it saves then, Artwall only takes over the names. A work whose match has its title is never asked about.
- **The language of a title that nobody told** comes from the Curator too: of a file, of a source that does not mark it, and of a web page. A title of a source counts as English when it stays untold and the work has one in another language, because it would no longer show in English otherwise.
- **Without a match**, the title of the file is translated when it is in another language, also in an English Artwall, and stays as the original. One that is only the name of a file, such as "IMG 2041", stays as it is.
- **Beside a title that a user typed**, that of a source is added only when the source has the title of the user too, in any language. Otherwise the Curator translates the one of the user. A title that a user cleared in a language stays empty there.
- **An artist's name** comes from the match and its item in Wikidata. Without a match, Artwall looks the name up in Wikidata, and takes the names and the ID when exactly one artist with works there has it, also as an alias. A name that a user typed stays, also one from before Artwall kept languages, which shows in each language that it has no other name in. Otherwise the Curator gives the name, which makes nobody one with somebody else. For a work whose match has its title, a missing name of the artist alone is no reason to ask.
- **What the file gives is never lost** (`artworks/file_titles.py`). When a match has a title in the same language, that of the file is kept apart, where it shows nowhere, and comes back once another match leaves room for it. The same goes for a title that a user types or takes over in its place. It still tells which work it is, but a search on the wall does not find it.

### What it may save

Artwall checks what the model wants to save, whatever the model says (`curator/curating/saving/checking.py`). It refuses only what it cannot settle by itself, such as a style that is not in the lists or a match without its result. What it can settle, it leaves out or changes. It then keeps the save, and tells the model all of it as one list, so that the model can correct its notes.

- A match is a result that a source returned in that task, and saving a match without naming that result is refused. The title, artist, year, and link come from that result, and not from the model's text. Only the spelling of the artist can be another one, as told next.
- An artist that the art has already keeps one name (`catalog/saving/artists.py`). When the source writes the same spelling in another way, in capitals, without accents or words such as "van", or with the last name first, Artwall takes over the artist that the art has, also when that is one of their names in another language. It does so while saving, so works that are curated at the same time count too. A name that a user filled in goes first, then the one that most works have, and one in capitals only when there is no other. When the art only has names that are like it, such as Jan Asselijn for Jan Asselyn, the Curator is asked once which of at most five it is, or that it is somebody else. It can only choose one of those names, and otherwise the name of the source is saved. The source stays the origin. Names that were only read from file names count least, because they are often what the Curator corrects: the source's way to write one goes before them, and the Curator hears which of the names are like that. Names of AI images and other pictures are never told. When the same result is found again later, it counts as by the artist of the work, although it spells the name in another way.
- A lead from the web is never a match, because its title is the name of a page. What the Curator says about it with the words of a page is one. That is confirmed only when Artwall recognized the work in the picture, and the title has a proof: it is in the caption of a recognized picture on that page, it is the title of the user's file, or a page on another website that shows the work has every word of it. A caption that Tavily gives only counts when its words are in the text of the page. Without a proof, Artwall tells below the notes "Match not confirmed: only artvee.com gives this title." Two shops can copy each other, so a proof does not mean that they are right. Only a confirmed match brings the text of its page, to write a description from.
- When the web could be searched and the Curator gives a work up without that, it is asked once to do so first.
- A year that a work has stays when the match names none. Without a year on either, it comes from another result of the task in which Artwall recognized the work as well, with the same artist and the same title as the match, and that result's source and link are its origin. When WikiArt has to be asked for the link and cannot answer within 20 seconds, or its hour is used up, the year is saved without it. The year of a copy by another artist, of a study, or of a result that only looks alike is never used. When such results name different years, the year stays empty.
- The title of a result is that of the work when a source, the file, or a user gave the work that title, in any language that either has. A translation by the Curator counts as another title, also when Artwall searched with it, when a user took it over for another work, and when Artwall named a file after it, whatever becomes of that name ([ADR 10](adr/0010-artwall-in-more-than-one-language.md#what-proves-a-match)).
- A match with another title than the file's is only saved after the Curator has looked at both pictures. When it cannot see pictures, the artist has to be the same, and Artwall's own comparison has to recognize the work by its details.
- A match under another artist's name than the file's is only saved after Artwall recognized the work in its picture, or after the Curator has looked at both pictures, also when the title is the same. It can be the engraver, but also somebody who made a copy. Other spellings, a shorter name, and a name that is turned around are the same artist, and so is "attributed to". The artist and the result are compared by every name that Artwall has for either, but not by one that only the Curator gave, and a name that says father or son goes before the others. "After" the artist, a workshop, or a relative is another one. Artwall knows such words in English, Dutch, German, French, Spanish, and Italian ([Adding a language](languages/README.md#what-it-brings)). The artist is the one that you, a file beside the picture, or a source told, or otherwise the one in a file name such as "Artist - Title". A name that was only read from the file is a guess: the artist can stand anywhere else in the file name as well, and when the title of the result stands in the place of the artist, as in "Winter Landscape - morning", the file tells no artist. When nothing tells the artist, this does not apply.
- When Artwall recognized the work in a result by the same artist, and the Curator finds no clear match, it is asked once to look again, because files are often crops of the whole work. When it says so again, that is kept, and Artwall tells below the notes that it recognized a picture, and why the Curator disagrees. A picture by another artist is not enough to ask, because it can be a copy, and neither is one when nothing tells the artist of the work.
- A match that no picture confirmed is saved with its details like any other, and marked as **Match not confirmed**. It is confirmed only when Artwall recognized the work in the picture of the result. That the Curator looked at both pictures and is sure can be enough to save a match, but never confirms it, because the Curator can take another work of the same place for yours. Artwall tells below the notes why a match is not confirmed: the source gave no picture, Artwall did not recognize the work in it, or Artwall did not compare the pictures, such as when there was no time left. When there is a picture, it also tells whether the Curator looked at both and found the work the same. When Artwall recognized the work in another result by the same artist, the Curator is asked once to save that one instead. When it recognized the work in any other picture, such as one on the web, and compared the picture of the match without recognizing it, the Curator is asked once whether it is sure. A result of a source that shows the work, by whomever it is, may be the match, and is offered as that. A page on the web only makes the title that it gives doubtful. The Curator can save the same match again.
- The mark belongs to the match that the details come from. It goes away when a user saves details, or when a later run confirms the match. The notes stay as they were written then, so they can still say it after the user checked the work. It stays when a later run finds no match, fails, or only looks at the style, tags, or collections, and below the notes stands then that the match from before is still not confirmed, unless the run failed. When a match is confirmed while details from an earlier one stay, such as when only missing details are filled in, the mark goes only if each of them is from the confirmed match too, by its source and link, or says the same as it. Two works can have the same title and artist. Otherwise Artwall tells below the notes that such details stay. What the user filled in never keeps the mark. The mark goes along with a changed file, a copy that becomes a work of its own, and a missing work that returns. A work that waits and is no art any more loses it with its status. Matches from before structure 13 of the catalog have no mark, because nobody knows how they were found.
- A result is given by its reference. Other text around it does no harm, as long as it has exactly one reference of the task in it.
- Without a match, the results that the Curator considered are kept, at most 10, each given as its reference with why it is another work. One without a reference of the task is left out.
- What Artwall tells below the notes is about the Curator's latest run that succeeded, and why the Curator gave up since. It is kept apart from the Curator's words, as codes (`curator/curating/saving/notes.py`, and `curator/queue/status.py` for why it gave up). So it follows the language of Artwall, while the notes stay as the Curator wrote them. A reason of the Curator, such as why no style fits, is a value of such a code in the Curator's own words, kept with the language that they are in (`artworks/reasons.py`). So is why a result is another work.
- Notes have at most 600 characters, without what Artwall tells below them. Longer ones are not refused, because that costs the model a try: Artwall shortens them after a sentence, or between words when that would keep less than half of what fits. It does so as well with the reasons, with why a result is another work, and with what belongs in a suggested entry. Notes and reasons of more than 10,000 characters are refused.
- A description is rewritten from the match, or from what Wikipedia tells about it. A text about another result is refused, also when Artwall recognized the work in that result as well, because that can be another version with a story of its own. A description has two to four sentences and at most 500 characters. A longer one is cut after a whole sentence, and refused only when fewer than two sentences would be left. One from the file or the user is never rewritten, and when only missing details are filled in, neither is any other description that the work has. The Curator is told so before it starts, and one that it gives anyway is left out.
- Before a work without a clear match is kept, Artwall asks the sources again that did not answer earlier in the task, because they took too long, could not be reached, or had an error of their own. Each search or list that failed, of Artwall itself or of the Curator, is asked once more, for two minutes at most, as long as the task has time left to look at what comes of it. The Curator gets the new results, and can still save a match. It also hears which sources answered without anything new and which stayed silent, so that it can correct its notes. When a source stays silent, Artwall tells below the notes which one, so that you know that the work is worth curating again. A source that stays silent for one search is not asked for the others.
- A style, tag, or collection is one that it may use. Another style is refused, because only the Curator can tell which one is the closest. Other tags and collections are left out. It can suggest new entries, at most 5 for each list, which wait until a user adds them. One that the list has already is left out, and so is one with a name of more than 100 characters, because a part of a name is another name.
- A style is expected for every work, with or without a match. When the match names one, the Curator chooses the one in the lists that it belongs to, and the source is its origin. When it gives another result as the origin, the style counts as its own choice. Otherwise the Curator judges by the picture, the artist, and the year, and is the origin itself. The name of a folder is only a hint. The first time that it saves a work without a style, it is asked to save it again with the closest one, or with the reason why none fits, which then stands below its notes. Suggesting a new style is no reason by itself. It is asked only once in a task, so a second save without either is kept. It is never asked when the style stays as it is or when it may use no styles.
- Tags are expected too, but not required. A work without tags that say something about it is kept, and the Curator is asked once to save it again with those that fit. Tags from the file do not count, unless the Curator chose them as well.
- Tags and collections from the file or the user are never taken off.
- What a user filled in, cleared, or removed never changes. When something that the Curator saves is left out for that, it hears which, so that it can correct its notes.
- What Artwall asks before it keeps a save comes in one answer: about a recognized picture, a style, and tags, with what the sources had to add. About pictures it asks one thing at a time. It asks for each once in a task, so a Curator that does nothing of it is done with its third save. About a recognized picture it asks once when the Curator saves another result that no picture confirmed, and once when it gives the work up. A save that was kept stays until a later one is kept. When fewer than 6 requests or 150 seconds are left of the task, it asks for nothing more and keeps what it gets.
- When a task fails or reaches a limit, nothing is saved.

### What it did

Each tool tells the steps that it took, and why something did not work, each as a code with values and in English (`curator/steps.py`). The code is for users: the page makes words of it in their language, on the Curator's page while it works and under **What it did** on an artwork's page, where the steps of its latest task stay. The English goes to the model and to the log. Titles and words that were searched for stay in a step as they were then.

Before there were codes, the catalog had the English sentences. The upgrade made codes of them, but only of those that a release had word for word (`catalog/upgrades/step_codes.py`). Any other stays in English until the work is curated again. It also took what Artwall told out of the older notes, where both were one text (`catalog/upgrades/note_codes.py`). When it is not sure, such as with a source whose name it does not know, all of it stays with the Curator's words.

### Its queue

The queue is in the catalog, so it survives a restart, and no work is done twice. Works that a user asked to curate again or to translate go first, then those that a user chose or added, then the rest in the order of the wall. **Works at the same time** says how many run at once.

- **The model does not answer about something:** Artwall asks it a tiny question right away, "Answer with one word: ready." (`curator/queue/blame.py`). When it answers that, it is there, so that work, translation, or name is to blame. That is a failed try, and the queue goes on. When it does not, the model is away. The queue waits, asks the tiny question again every minute, and goes on once that has an answer. However long it takes, that costs nobody a try. Each time the model gets longer for its answer, up to what any request may take. A slow computer can still be busy with the text that it did not finish. So something is to blame too when it had no answer, the model answered after the wait, and then the same happens again.
- **A task fails:** it is tried three times. Then the work is "Unable to match", or keeps the match that it had. Its notes stay, with the reason below them until a run succeeds. When the picture of a work without a match changes, the work waits again, because the Curator may have seen a damaged one.
- **WikiArt's hour is used up:** the Curator goes on without it, with Wikipedia and the web. A match that Artwall confirmed is saved, unless it is from WikiArt itself and still lacks its details. Otherwise nothing is saved, and the work waits until WikiArt can be asked and is then curated again, while the others go on. That is no failed try. When only WikiArt is on, the model is not even asked. When WikiArt said itself that its limit is reached, one small request finds out for all works that wait whether it answers again. Which works wait is not kept: after a restart, each is tried once more.
- **The web searches of the month are used up:** the queue goes on without them. Below the notes of a work without a match stands that it is worth curating again.
- **Curating again** replaces only what came from the file, a source, or the Curator, and only with something better.
- **Translating** shares all of this, but it has entries of its own (`catalog/translating/queue.py`), because an entry for curating replaces the status of a work. No work is curated or translated twice at the same time, or both. The queue tells what it is still at when it takes the next ones, because a work can wait again before that ended, such as after stopping. `catalog/queue/taking.py` takes the next of both, and the names of an order, many at once. One that waits for both is curated first, and then only gets what is still missing.

### Its log

**Curator's log** in Settings keeps the full record of the 100 latest tasks, without keys or pictures. It is off by default, and switching it off removes it.

## Frames

Artwall opens every connection to the TV itself, so sending needs no open ports. While somebody looks at the page, it asks the TV about once a minute what it shows. A TV with a new address is known again by its own ID once you enter that address.

Samsung does not document this interface, so an update of the TV can break it. [ADR 4](adr/0004-sending-directly-to-frame-tvs.md) tells more.
