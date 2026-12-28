# Artwall in more than one language

> **Status:** Accepted, on 2026-12-27, for ticket #120. It is built in parts, and each part adds what it decided here.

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

Until every part has moved, the server also sends sentences, and the browser shows them as they are.

## Entries with hidden IDs

A name that can differ between languages cannot tell an entry apart. So each style, tag, and collection has a hidden ID, and works, saved searches, and earlier names point to it (`catalog/lists/`, structure 18).

- An ID is never used again, also not after its entry is removed. An entry that is added with the same name is another one.
- The code above the catalog gets names and gives names. Only `catalog/` knows IDs, so what a name means is decided in one place, `catalog/lists/ids.py`.
- A name that no list has gets an entry too, which no list shows. Otherwise a tag that a user took off could come back once its entry left the list, and a saved search would lose what it asks for. Such an entry goes when nothing points to it.
- An entry knows which starter entry it is by its name when it is added, and keeps that when a user renames it.
- What a work has is kept by a number of the work, and not by its Artwork ID. That ID has 71 characters and changes with the file. With 50,000 works, grouping by tag took almost four times as long with it as with names in the works, and takes less than half as long with the number.
- Names that only differ in capitals were one filter already, but for collections. The upgrade makes them one everywhere: as a user spelled it, or else as most works do. Entries of the starter lists, and those that a user made or changed, keep their spelling.

## Considered options

- **A library.** On one small page with both languages, FormatJS added 7.6 to 15 kB, i18next 25 kB, Lingui 4.4 kB, and Paraglide 3 kB, and messages of our own 0.6 kB. The sentences that code builds are the hard part, and each library needs a function of our own for them. Lingui is the better choice once translators from outside help, because translation tools cannot read TypeScript.
- **Sentences from the server in the chosen language.** What is stored would stay in its first language, and the server would need tools for translating as well.
- **One set of messages for both sides.** With codes, only the browser needs words, so they only share the list.

## Consequences

- Whoever translates edits TypeScript.
- A message that forgets one of its values still passes the type check.
- Nothing finds a sentence that somebody writes in a component. The coding standards forbid it, and a walk through every screen in both languages is to find what was left.
- Other programs that use the API get codes where they got sentences.
