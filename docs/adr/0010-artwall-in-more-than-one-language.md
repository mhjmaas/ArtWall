# Artwall in more than one language

> **Status:** Accepted, on 2026-12-27, for ticket #120.

Artwall speaks one language for everybody who uses it, which a user can switch at any time without losing anything. English and Dutch come first. No rule is made for Dutch alone: what a language needs for itself is with that language. [`docs/languages/`](../languages/) tells what a language brings.

## The words of the interface

Artwall has typed messages of its own, without a library.

- A message is a text or a small function. Each feature has `en.ts` and `nl.ts` beside its components, and `messages.ts`, which puts them together. The shared parts have theirs in `frontend/src/lib/language/`.
- Dutch has the type of English, so a message that is missing, or that needs another value, fails the type check.
- `lib/language/writing.ts` wraps the browser's `Intl` for numbers, plurals, times, days, and lists. English is `en-GB`.
- A sentence is written whole for each language. A template with places to fill in cannot say "uit de jaren 1880" and "van vóór 1600" in one heading, and a function can. The headings get the filters as data (`lib/headingFilters.ts`), and each language makes its own title and the line below it.
- Components get their messages through a React context, so everything follows a switch at once. A module without React gets them passed in. An error is kept as an error and gets its words when it shows, so that it follows too.
- What goes wrong can have a heading: a title, what to do about it, sometimes a soft note, and one sentence for where there is no room for a heading. `titled` of `writing.ts` makes that sentence unless a message has its own. The words of a code can be this too, so that a problem has the same words in a box, under a field, and in a line.
- All languages are in the page. The page starts in the language that its `<html lang>` names, which also tells the browser and screen readers.

## Codes in place of sentences

The server sends and stores what it tells a user as a code with values, `{"code": "folder-not-there", "values": {"folder": "Prints"}}`, and the browser makes the words. So a stored text follows a later switch, an open page changes without asking again, and the server compares codes and not its own sentences.

- `backend/src/artwall/core/codes.json` lists every code with its values, each with an example that tells what kind of value it is. The codes stand in groups, so that the words of each can have a file of their own. The server refuses to tell anything else, and the browser's words have the type of that list. So a code without words fails the type check.
- A code is never removed once it was released, and never gets another meaning or other values, because a catalog can have it. A release records its codes in `backend/tests/core/codes/`, as each structure of the catalog is recorded ([ADR 5](0005-updates-keep-the-users-data.md)), and a test compares them.
- What tells a refusal by Artwall from an answer of a proxy is that it has a code, for requests that something in between can answer, as when a picture is sent.
- A value can be a code itself: "could not search Wikidata" has as a value why, which is any code of a source. So neither has to know the sentences of the other, and the language puts the two together.
- What an earlier Artwall stored as sentences becomes codes in an upgrade, but only a sentence that matches a known one as a whole. The rest stays as it was, in English, so a stored text is a code or words. `core/known_sentences.py` reads them, and the tests have every sentence that a release could store.
- A name that comes from somewhere else in one language has words for what that calls it, and else stays as it is told. So a mat has a name for the ID that the TV gives it, and one that Artwall does not know keeps the word of the TV.
- What filters and groups works without being a name of a user's is a code too: the periods, the Favorites, and the works without an artist, a style, a year, a tag, or a collection. An artist can have any name, so an address has `~none` for the works without one, and `~~` before a name that would mean something else. The words that addresses had before stay readable for good, on the server and in the browser.
- The logs, and what Artwall tells the Curator's model, stay in English.

After an update, a page that is still open can meet a code that it has no words for. It then says that it has to be loaded again.

## Entries with hidden IDs

A name that can differ between languages cannot tell an entry apart. So each style, tag, and collection has a hidden ID, and works, saved searches, and earlier names point to it (`catalog/lists/`, structure 18). [Artists](#artists) are entries too.

- An ID is never used again, also not after its entry is removed. An entry that is added with the same name is another one.
- The code above the catalog gets names and gives names, so what a name means is decided in one place, `catalog/lists/ids.py`. Only the routes of the lists tell IDs and take them, because a user who changes or removes one of two entries with the same name has to get the one that they see.
- A name that no list has gets an entry too, which no list shows. Otherwise a tag that a user took off could come back once its entry left the list, and a saved search would lose what it asks for. Such an entry goes when nothing points to it.
- An entry knows which starter entry it is by its name when it is added, in any language, and keeps that when a user renames it.
- What a work has is kept by a number of the work, and not by its Artwork ID. That ID has 71 characters and changes with the file. With 50,000 works, grouping by tag took almost four times as long with it as with names in the works, and takes less than half as long with the number.
- Names that only differ in capitals were one filter already, but for collections. The upgrade makes them one everywhere: as a user spelled it, or else as most works do. Entries of the starter lists, and those that a user made or changed, keep their spelling.

## Artists

An artist was text on each work. Now each is one entry for all of their works, with a name for each language (structure 20). They are in the same tables as the lists, but in none of the lists.

- **Who said that a work is by Bosch is kept with the work, and who gave a name of Bosch with the name.** These are two origins: a user can say that a work is by an artist whose name a source gave.
- **Another name on a work is another artist for that work alone**, in every language: the one in the art who has the name, in any language, or else a new one. A user who types a name only looks at this work, so nothing else may change. No artist counts in every language too.
- **Two artists are never made one by their names alone**, also when they show the same one: there were two painters called Jan Brueghel. Only [a source](#names-from-the-sources) can show that they are one. A name in other capitals is no other name, and was the same filter already.
- **One name in other capitals corrects the artist**, and so all of their works. What a user saves now wins, typed or taken over from a source, also over what a user typed before, because it is what they see and want at that moment. What the Curator finds never changes the spelling of a user.
- **Who shows a name goes before who only has it in another language**, also for the Curator.
- **Every name of an artist counts for good**, also one whose language is not known. In the lists such a name gives way, because a user can want it for a new tag. Nobody gives the name of an artist to another one.
- **The language of a new name** is the chosen one when a user typed it, English when it comes from Wikidata, WikiArt, or an American museum that Artwall brings, and otherwise not known (`artworks/text_languages.py`). One from a file gets the language that a sidecar with that name tells, also later (`catalog/files/sidecars.py`). The upgrade goes by the same rule. A name that such a source gave to one work is English on all of them.
- **An artist goes with their last work**, missing work, or saved search, because no list offers them. So the filters have nobody without works, and the catalog no names that nobody can find.
- **An artist keeps the ID that Wikidata has for them**, which [a match](#names-from-the-sources) fills in.
- **A search looks for artists among the names of the entries**, in every language, and for titles in the works. So another name for an artist writes no work. An index with all that a search looks at makes up for looking in two places: with 50,000 works a search takes little more than half as long as before, and publishing a scan 11% longer.

## The chosen language

One language counts for everybody. It is in a settings file of its own, `language.json`, because it stays when the catalog is started over (`language_choice/`). Without the file nobody chose yet, and it is English until the first-time setup finds one. The first page to open that setup proposes a language, and the server keeps it only when there is none, so two pages never disagree. Why it was that one is kept beside it, because the setup says so when it was Home Assistant. An update keeps English as the choice of whoever had Artwall already, so nobody is switched by their browser.

- The catalog has the language too, in one row (`shown_language`). So whoever reads a snapshot gets its names, their order, and the language from one transaction, and what is worked out for a snapshot never mixes two languages. At startup the catalog follows the file.
- A switch raises the number of the snapshot, so all that is kept for one is worked out again, and open pages follow as after an edit. The events that they listen to tell the language.
- A switch writes no work, because works point to entries. With 50,000 works it takes about 2 ms, and an edit about 1 ms. The filters and groups are then worked out again after either, which takes much longer.

## A text for each language

Each name of an entry, and each sentence about what belongs there, is a row by entry and language in `entry_texts` (structure 19), with its origin, the language that it was made from, and whether it is outdated.

- **One rule for what shows**, `languages/showing.py`: the chosen language, English, any other in the order of their codes, and last a text whose language is not known. A text that was emptied in the chosen language shows as empty, and one that was emptied elsewhere is passed over.
- **"Not known" is a language of its own**, with the code `und`. A name from a file has it, unless a sidecar tells its language, and so has every name of an older catalog but the original ones of the starter lists. A guess could hide a text behind another one, or have it translated from the wrong language.
- **What shows is stored with the entry as well** (`name` and `description` of `list_entries`), and worked out again when a text or the language changes. So whatever reads, sorts, or counts names needs no rule. That is for entries, of which there are few, and not for the texts of works.
- **What a name means** is decided in `find_entries`: in any language, first an entry that has it in the chosen language, then one that shows it for want of another, then one that a user called so before, and then the older one. Files also follow the names from before a rename or a removal, unless an entry shows that name now.
- **A name in a language that is not known gives way.** Once its entry has another name, it only tells files and addresses what the entry was called before, and a user can give it to a new entry. Otherwise somebody who only uses English could not use a name again after renaming its tag, which always worked.
- **A translation becomes outdated** when the text that it was made from changes, unless a user typed it. It still shows. That rule, and what one takes over from another, are in `artworks/texts.py`, which knows no tables.
- **A name that nobody sees never stands in the way.** In Settings, only a name that another entry shows is refused, or combines the two. So a drink can be called "beer" while a bear is "beer" in Dutch.
- **Combining keeps what the entry that stays shows.** When a name that it takes over would show in its place, the one that showed becomes the name in the chosen language, as a rename does.
- **Two entries can show the same name**, when a translation of one is the name of another. Artwall never combines them by itself. A work that is stored again keeps the entries that it has, also when the name alone would mean the other one. A user can combine them, or keep both, which `kept_apart` remembers by their IDs.
- **An address has the name, and only where it must the ID.** "haven~72" is the tag 72, read as a name first. The ID is added when the name leads to another entry in any language that Artwall is offered in, and not only in the chosen one: an address does not tell in which language it was made, so "haven" would find another tag after a switch. So somebody who uses English, with a tag "haven" of their own, has the ID in its address as well, because the tag "harbour" is called so in Dutch. Saved searches are sent and told in the same way.
- **What the Curator suggested** is added in the language in which the Curator wrote it, which the suggestion keeps (structure 24). It shows as it is after a switch, so the chosen language would be the wrong one.

## The texts of a work

The title, the description, and the Curator's notes of a work are rows by work and language in `artwork_texts` (structure 21), with the same facts as the names of entries. The year and the kind have one value. The rows have the number of the work, so they stay where they are when its file changes, goes missing, or returns.

- **Each detail looks for its own text**, by the one rule for what shows. So a Dutch title can hang above an English description. What shows is worked out while reading, and a switch writes no work.
- **What a user types is in the language of the form**, which the request to save can tell. What a user leaves alone is not saved, or it would count as a text in that language and never be translated.
- **An emptied description stays empty in that language.** A text of which the language is not known goes completely, because nobody can tell where else it was meant to stay. An emptied title shows the next one, and the only title cannot be emptied. The name of a file is no title for this.
- **Nothing that a user typed is replaced by a text for another language**, also not when that is taken from a source. Then the text of the source stands under the language of the form.
- **"Not known" stays below what a user types.** An older title that is probably English shows no more once there is a Dutch one, but it is kept until somebody tells its language. Storing it as English would be wrong for everybody who typed Dutch into an Artwall that only spoke English, and such a guess could not be told from what somebody knew. Only the count of what is lacking takes it for English, which changes no text ([below](#fetching-names-for-works-from-before)).
- **The same text is stored twice** when it is right in two languages, such as "Mona Lisa", and not once with a mark that it counts for both. That is simpler, most people keep one language, and a copy becomes outdated by the rule for every translation.
- **Another match makes the texts of the old one outdated**, also of a detail for which the new one has nothing, and the notes in other languages with every run. A text goes when it would hide that of the new match in every language: an English one below which a title from somebody's own source would never show.
- **An outdated text is no text to translate from.** A detail of which every text is outdated is not missing in any language, because only the Curator or a user can say something new about it. Otherwise somebody who never switched would be offered a translation into the language that they have.
- **A text that the Curator kept says so**, because equal words tell it only until the original changes.
- **The short reasons of the Curator** have their words by language inside the codes and the results that they belong to, and not in rows. They are replaced as a whole with each run, so they need no origin and are never outdated.
- **The text to search in** has the titles in every language, one below the other (structure 22). So the same words find the same works after a switch, and it writes no work. The price is that somebody who only uses English finds a few more works, by the Dutch titles that a source gave.
- **The upgrade guesses only where it is nearly sure:** what the Curator wrote and what English sources gave is English, and a text from Wikipedia has the language of its link. What was typed, or came from a file or any other source, is not known. A description that was emptied counts as empty in English, because that was the language of Artwall.

## Names from the sources

Wikidata and the Rijksmuseum answer with the names of most well-known works and artists in many languages. Artwall keeps them at a match for every language that it offers, whichever one is chosen, and no model decides about them (`lookup/results/in_languages.py`). That takes no more requests than before.

- **The title of the article in Wikipedia goes before the label in Wikidata**, without a last part in parentheses, because a label often repeats the English title or describes the painting: "Het slavenschip" and not "The Slave Ship". The same goes for the names of artists.
- **English is the exception:** there the label counts, as it always did. So whoever only uses English sees the same titles and artists as before.
- **A title that is the same in another language is left out**, because it can be an original title that nobody translated, and the Curator can decide that better. It is only compared with English, German, French, Spanish, Italian, the languages that Artwall offers, and the one for all languages. Small languages take over titles from larger ones: of 200 well-known paintings, comparing with every language would lose 7 Dutch titles, such as "De Nachtwacht", "Het melkmeisje", and "De sterrennacht".
- **A title for all languages** (`mul`) is in a language that is not known. Beside a title in another language it counts as English, or that other one would show in its place.
- **A match always gives a title**, the one that Artwall showed before.
- **By hand, every title comes along**, also one that is the same in another language: the user has looked at the result, and chose it.

**Two artists become one without asking** when a source shows that they are the same person (`catalog/lists/artists/one_artist.py`). That cannot be undone, so in doubt they stay two:

- **The same ID in Wikidata** shows it. Different IDs show that they are two, also with the same name. Then a work that is matched with the one does not go to the other.
- **Exactly the name of the one, which a source has for the other,** shows it too: when Wikidata calls Hieronymus Bosch "Jheronimus Bosch" in Dutch, and the art has both. That both have one name already shows nothing. Neither does a name that two people in Wikidata have.
- **Nothing shows it when another name says that they are a father and a son,** the second of that name, or a follower, not even the same ID. A source can call Jan Brueghel II "Jan Brueghel" in Dutch. So he does not get the works of somebody who shows that name, and whoever types it in English does not get him.
- **Only a confirmed match shows it**, or a user who takes the artist over from a result. Another match gives names, but no ID, and it leaves out a name that somebody else has.
- **What only the Curator said never does:** neither a name that it gave, nor that the artist of a match is one that the art has under another name.
- **Two for whom a user typed different names in one language stay two.** A name whose language is not known can be in any language, so it counts for each. A name counts as typed also when a source or a file had given it before. Older catalogs only tell with the work that a user typed its artist, and that counts too.
- **No name is lost.** In a language where both have one, that of a user stays, then that of the artist whom a user just chose, and otherwise that of the one who was there first. The other one still leads to the artist, from files, sources, addresses, and what a user types (`earlier_names`).
- **A name that a user typed goes on to show**, also when nobody knew its language and the source has one in English.

**A user can say that two artists are one**, or that an artist has another name (`catalog/lists/artists/same_artist.py`). The form asks it below the artist, for every other name and not only for one that looks alike, because then "El Greco" and "Domenikos Theotokopoulos" could not be joined anywhere:

- **The server decides which question it is,** and the answer names it: the kind, and the artists with their IDs and names. Saving works the question out again in its own transaction, and refuses an answer to another one. Otherwise a yes to a new name could make two artists one when somebody gave that name to another work meanwhile.
- **Only different IDs in Wikidata are no question.** That a user typed both names, or that one tells of a son, keeps Artwall from combining by itself, and not the user.
- **The one whose name was typed stays,** with their name in the language of the form, because that is what the line says. In other languages the rule above goes on: what a user typed goes before a source.
- **A name whose language nobody knows becomes the English one** when English showed it and the artist gets a name in another language, also by becoming one with somebody. Otherwise that name would show in English too. A title is never guessed to be English like this, but an artist differs. The name counts for all of their works, so a user who names them in Dutch would rename them in English everywhere, without seeing it. A title is of one work. Most names are also right in several languages, while a title in the wrong one would count as there, and nobody would translate it. The price is that an old Dutch name can count as English. Then an English one from a source does not replace it, and a user has to type it.

## Fetching names for works from before

An order for translations starts by reading the names from the pages of the matches, for all of its works and without a model ([How it works](../how-it-works.md#fetching-titles-and-artists)).

- **Its works wait in tables of their own**, by the number of the work and the language, and not in the Curator's queue: an entry there replaces the status of the work, and has room for one language. The Curator takes them from there, in one line with the works that it is to curate: each has a place and a time in that line, and a step, which is a source to ask or the Curator. An order counts only the works that belong to it, so one work that somebody asked for needs no order.
- **The catalog remembers whether somebody switched.** What is lacking cannot tell that, and neither can the choice, which everybody has. Only a switch with works that were curated or checked counts, so choosing the language in the first-time setup does not. It is kept with the catalog, and not in `language.json`, because it is about those works: with an empty catalog, nothing is left from before.
- **A text in a language that is not known is not lacking in English.** It keeps the language "not known", and gives way to a text in a known one as before: only the count, the offer, and "missing" on a work take it for English. A user who switched to Dutch and back would otherwise be offered English titles for everything that was typed before Artwall had languages. The price is that a title from a file in another language, such as "Die Ernte", is not offered in English. The Curator still tells its language when it curates the work.
- **A work that fails costs no other its names.** Works share a request, because 1,000 works of a museum take 41 requests that way and 1,000 more otherwise. So what was answered is saved, and a request that fails twice is asked for in halves, down to the work that it is about.
- **What a source was asked is remembered in the catalog**, by the page of the match. The kept answers of the sources go after 30 days, and an answer without a Dutch title would be asked for again and again.
- **There is one Stop** for every order. Two orders only exist after switching to and fro, and whoever stops one wants quiet.

## What the Curator writes

The Curator writes in the chosen language alone, and not in English as well, because most people keep one language ([How it works](../how-it-works.md#the-language-of-the-curator)).

- **What the model is told stays in English**, with one line on the language. Four models that were tried all wrote in the language that was asked for with that. So whoever only uses English has the same Curator as before, and a new language brings a few words and no translated prompts.
- **Artwall tells the language of a text by its small words**, and not the model. That is free, and right for every text of some length. It decides only on a clear lead, because a text that is wrongly taken for another language would be asked for again and stored in the wrong place. A short title tells nothing this way.
- **A text in the wrong language is no reason to refuse a save.** The match is worth more than the words, and a refused save counts as a failed try. So the first save is kept while the Curator is asked once more, and what it saves then only changes the texts that are in the right language now. A model can answer the question with less than it had, or with no match at all.
- **The Curator hears what it suggested before, but not while everything is in English.** Artwall only recognizes the same name, and a dismissed entry can come back under another one. Somebody who only ever used English keeps the Curator that they had, so there the model is told nothing new.
- **Quotation marks change only when they are certainly a pair.** An apostrophe that became a quotation mark would be a mistake of Artwall's in a text that was right.

## What proves a match

**A translation by the Curator never proves a match.** "Boerderij in de sneeuw" and "Farm in the Snow" by one artist can be two works, and a title that Artwall made itself would confirm itself: it searches with it, and some source has those very words.

- Titles that a source, the file, or a user gave count in every language. So "De Nachtwacht" matches "The Night Watch" by the title alone when the source has both.
- One that only the Curator translated counts as another title, so the pictures have to tell. It may be searched with, because a search proves nothing. This follows the origin that is stored with each title, so it holds after a restart, and for a title that a user takes over from another work.
- A picture that is added gets a file name from its title. When that is the Curator's, Artwall notes it (`file-name` in `artwork_texts`), or the name of the file would count as a title that somebody gave. From then on, the words of the translation in a file name prove nothing, also when the work gets another title or artist, when the file gets another name, and when its name had no room for all of the title. A name counts again when at least half of the words of a title in it are not from the translation, so "Snow at Louveciennes" is still itself. The price is that such a file with a very similar name of its own needs the pictures. That note goes when the catalog is started over, and then the name of the file is all that is known.
- What a user types counts, also when it is the same as what the Curator said.
- An artist is compared by every name but those that only the Curator gave. That is the safer side: a wrong name would make a work by somebody else count as one by this artist.
- `curator/tools/own_titles.py` is the one place that decides which titles count, for everything that compares them.

The price is that a model that sees no pictures misses a work whose title is only the same in translation, unless Artwall recognizes the picture.

**The Curator gives a title, and Artwall tells who it is from.** A model that has to say whether it used, kept, or translated a title can be wrong about that, while the titles are there to compare with. A title is asked for in the goal and with the first save, because a question afterwards takes a request more.

**The title of the file is kept when a match takes its place.** It has a place of its own in the catalog (`file-title` in `artwork_texts`), because a language has one text. Nothing but the file has the words of a sidecar, and they go on to tell which work it is when the match was wrong. It is not searched on the wall, because nobody could see why a work is found.

## Translating a work

- **A text that names something hidden is not sent, and not asked for again.** The Curator's notes can name a folder from before it was hidden. Leaving out only the name would change what the user reads, and trying it each time would count as a failure of the work. So the text is held back until something else is hidden or shown. The price is a note that stays in its language, and nothing tells why. The guide does.
- **In doubt it counts as hidden.** Artwall does not keep what the model was told when it wrote a note, so it looks for names: of folders, of artists by their whole name or their last name, and of pictures. A folder "Sunset" with AI images holds back a note about a sunset. Of 40 made-up notes, 20 hidden folders with usual names held back 5. Words that folders are often called do not count, nor does a folder with the name of an artist whose art hangs too.
- **The title or file name of a hidden picture counts when it says enough:** with three words that say something, with the ending of the file, or between quotation marks. Otherwise a photo "Sunset" would hold back what a folder "Sunset" does, and people have thousands of photos. So a title of one or two words that a note has without quotation marks still reaches the model.
- **In doubt a translation is kept.** A refused text costs a request, and correcting a good one made it worse when that was tried. So the checks only refuse what is certainly wrong. A sentence that was added or turned around, a remark of the model, and a decade that lost its century are for a reader to find.

## Translating many works

- **The names go before the works, in a queue of their own.** One name is on hundreds of works, so asking with each work would ask hundreds of times, and in different words. The works wait for that, so a description can use the names.
- **An order waits for a model, and does not end without one.** Whoever connects another model removes the first one, and would lose days of waiting without a word if it did. The price is an order that can wait for ever, which Settings shows with the way to stop it.
- **What the model breaks on is told from a model that is away by asking it.** A server that fails on one text looks the same as one that does not work. Counting each time as a failed try would empty an order during a night without the server, and waiting each time would never end one. Whether other works succeed tells nothing about the last one. So Artwall asks a tiny question, with nothing of the collection in it, and only when something had no answer. The price is that a server which is gone for a second can cost one of three tries.
- **What failed is noted, and what still counts is looked up.** A note would have to be corrected after every way in which a work can get its text or be hidden. The price is that the wall with that filter takes longer when thousands of works failed.
- **What is to be made again is kept with the order, and not with the texts.** Marking the texts as outdated would have done with less, but then a work would lack its Dutch from the moment that somebody presses the button, and all of them would after stopping. The price is that an order can take works that lack nothing, so every count has to say which of the two it means.
- **A work waits by itself only for a language in which somebody wanted texts.** The Curator or a user gave it one there, and the language was switched before. Sources give titles in every language, so going by those would translate everything for who never reads it. The price is a title of an earlier match that only a source gave: it stays outdated until an order. A first match after "Unable to match" counts as another one, because the notes in the other languages say that nothing was found.
- **A match by hand counts as one of the Curator's**, or a user who corrects a work would leave the wrong one standing in the other language. Only what the user left in the form stays, because they looked at it.
- **The extra step after curating asks about a text whose language nobody can tell only after a switch.** A household with one language would pay a request for each of those works, and mostly hear that it is in that language.
- **A suggestion keeps its first name as what it is known by**, with the translations beside it. So a page that was open meanwhile can still add it.

## Considered options

- **Working out in every query which name shows**, in place of storing it with the entry. Every place that reads, sorts, or counts names would need the rule, to save a switch 2 ms.

- **A library.** On one small page with both languages, FormatJS added 7.6 to 15 kB, i18next 25 kB, Lingui 4.4 kB, and Paraglide 3 kB, and messages of our own 0.6 kB. The sentences that code builds are the hard part, and each library needs a function of our own for them. Lingui is the better choice once translators from outside help, because translation tools cannot read TypeScript.
- **Sentences from the server in the chosen language.** What is stored would stay in its first language, and the server would need tools for translating as well.
- **One set of messages for both sides.** With codes, only the browser needs words, so they only share the list.

## Consequences

- Whoever translates edits TypeScript.
- A message that forgets one of its values still passes the type check.
- Nothing finds a sentence that somebody writes in a component. The coding standards forbid it, and a walk through every screen in both languages is to find what was left.
- Other programs that use the API get codes where they got sentences.
