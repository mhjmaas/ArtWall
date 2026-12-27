# Adding a language

What a language after English and Dutch brings, who reads it, and when it can be released. Only a first part of this is built, so most of the files and commands follow later.

Any language in Latin letters can be added this way. Another script also needs a font, and a language without spaces between words needs other ways to compare titles and to tell which language a text is in. That is a project of its own.

## What it brings

| Part | What it is |
| --- | --- |
| Its page | The rules and words of the language, with the same parts as [`nl.md`](nl.md). Start here |
| The text | Every message of the interface and of Artwall's own sentences: an `nl.ts` beside each `en.ts` in `frontend/src/`, and the language in `lib/language/language.ts` and `writing.ts`. The type check names what is missing. Also the starter lists with their sentences, and the options page in Home Assistant |
| Small words | About 30 of the most usual ones, such as "the", "and", and "is", by which Artwall tells the language of a text |
| Words around an artist's name | "Follower of", "workshop of", "after", "attributed to", "the Elder", and "the Younger" |
| Words for nobody | "Unknown", "anonymous", and "unknown artist" |
| Words in titles | Articles and other small words that do not count, kinds of work such as "portrait" and "landscape", and what makes it another work, such as "study", "sketch", and "copy" |
| Decades and centuries | How it writes them, such as "jaren 1880", because the check of the years leaves them out |
| Headings on Wikipedia | Those of parts without a description, such as "References" and "See also" |
| Sorting | Its own order of letters, if that differs from English. In Swedish, Åkerman comes after Zorn |
| How to talk to the model | One line in English on the form of address and the quotation marks |

Artwall compares titles and artists with the words of all languages together, because it often does not know which language a title is in. So these words are there for German, French, Spanish, and Italian too, although Artwall is not offered in them: files and sources have names in those languages.

## Trying the small words

Try them on about 20 texts of Wikipedia, together with the lists of all other languages, because one can be taken for another. Every whole text has to be recognized. A rough list did that for eight languages, but not for Polish, Czech, and Hungarian, which needed a better one.

## Who reads it

- **Somebody who speaks it natively reads all of it** before its first release, in a spreadsheet with the English, the translation, where it appears, and an empty column for a better one. They also click through a trial version, because a word can be right in a table and wrong on a button.
- **The same reader judges about ten texts each from two or more models.** The guide says what they thought, with the date. A bad result does not stop the language, because the interface and the names from sources work without a model. The guide then says so.

## When it is released

- **Only when all of it is there.** A language is not offered in Settings with a part missing, and there is no trial label for it.
- **Nobody is switched to it.** It appears in the list in Settings, and the changelog says so. Only a new installation starts in the language of Home Assistant.
- **It is never taken away again,** because somebody's wall is in it.

What Artwall has already follows by itself. Starter entries that still have their original name get the new one. Works that were matched before get the names of their sources with an order for translations.

## Later releases

New sentences do not wait for a reader. They are released as Claude translated them, and are marked as not read yet in the spreadsheet until somebody has read them. The app does not show that, and the changelog names the languages that have such sentences. Dutch is the exception: the owner of the project reads all of it before each release.
