# Adding a language

What a language after English and Dutch brings, who reads it, and when it can be released. Only a first part of this is built, so most of the files and commands follow later.

Any language in Latin letters can be added this way. Another script also needs a font, and a language without spaces between words needs other ways to compare titles and to tell which language a text is in. That is a project of its own.

## What it brings

| Part | What it is |
| --- | --- |
| Its page | The rules and words of the language, with the same parts as [`nl.md`](nl.md). Start here |
| The text | Every message of the interface and of Artwall's own sentences: an `nl.ts` beside each `en.ts` in `frontend/src/`, the language with its own name in `lib/language/language.ts` and `writing.ts`, and what its page says before a script runs in `frontend/vite.config.ts`. The type check names what is missing. Also the starter lists with their sentences, in `backend/src/artwall/artworks/starter_lists.nl.toml`, and the options page in Home Assistant, in `home_assistant/translations/` |
| Small words | About 30 of the most usual ones, such as "the", "and", and "is", by which Artwall tells the language of a text: `usual` in the file that the next row names |
| Words around an artist's name | "Follower of", "workshop of", "after", "attributed to", "the Elder", and "the Younger". They are with the small words, the next two, the headings on Wikipedia, and how to talk to the model in one file, such as `backend/src/artwall/languages/words/dutch.py` |
| Words for nobody | "Unknown", "anonymous", and "unknown artist" |
| Words in titles | Articles and other small words that do not count, kinds of work such as "portrait" and "landscape", and what makes it another work, such as "study", "sketch", and "copy" |
| Decades and centuries | `years` in that file: the words before a number that is a decade, such as "jaren" in "jaren 1880", the word for a century, and what stands right before a single year, such as "in" and the months. The check of the years in a translation leaves decades and centuries out. Try them with sentences in `backend/tests/curator/translating/texts/` |
| Names of folders | `folders`: what folders are often called, such as "other" and "new", which tells nothing about a hidden one |
| Headings on Wikipedia | Those of parts without a description, such as "References" and "See also" |
| Sorting | Its own order of letters, if that differs from English. In Swedish, Åkerman comes after Zorn. `backend/src/artwall/artworks/name_order.py` is the one place for it |
| How to talk to the model | What the language is called in English, and in a few English words what a description does without, how somebody talks to the user, and the quotation marks, with the words by which a text tells about its own translation, such as "here is" and "translated": `called` and `writing` in that file. `backend/src/artwall/curator/writing.py` makes the one line for the model of it |

Artwall compares titles and artists with the words of all languages together, because it often does not know which language a title is in. So these words are there for German, French, Spanish, and Italian too, although Artwall is not offered in them: files and sources have names in those languages. `languages/words/parts.py` tells what each part of the file is for, and `languages/words/together.py` lists the languages.

**A word can say something else in another language**, and then it makes two artists one, or hides a match:

- **A word that is somebody's name** needs the words around it: "Schüler von" and not "Schüler", "stijl van" and not "stijl".
- **"Nach" and "naar" do not count in a title**, but in a name they say that somebody else made the work. The Italian "da" says so too, but it is also a part of names. So "da Rembrandt" is somebody else than Rembrandt, because it starts with "da" and he has none, while Leonardo da Vinci is himself however he is written.
- **"De Jonge" and "Le Jeune" are ages and last names.** Artwall tries both, and Jan de Jonge stays another artist than Jan Steen.
- **A word that says much in a title in any language** is no small word: "door" is Dutch for "by", and "sin" is Spanish for "without".

So add names and titles with such words to `backend/tests/support/names_in_languages.py` and `backend/tests/curator/curating/matching/test_titles.py`, together with the words.

## Trying the small words

`backend/tests/languages/texts/` has 20 texts for each language in a file of its own, such as `nl.txt`, with an empty line between them. They are written for Artwall, so that nobody else has rights in them: write them anew, like the Curator's descriptions and notes, and in words of their own. `test_telling.py` tries them together with the lists of all other languages, because one can be taken for another. Every whole text has to be recognized, and none of its sentences may be taken for another language.

- **A word that several languages have**, such as "in" and "de", belongs in the list of each of them, so that it tells nothing.
- **A word that is usual in names**, such as "van" and "von", belongs in none. Others in names, such as "der" and "della", are left out by themselves when they are among the words that join the parts of a name (`joining`).
- **Accents count:** "è" is Italian, and "e" is not only that.

Try the list on about 20 texts of Wikipedia as well, without keeping those. The six lists recognized all of 116 introductions about paintings, and took none of their sentences for another language. A rough list did that for eight languages, but not for Polish, Czech, and Hungarian, which needed a better one.

## Whether it fits

[The walk](../development.md#walk-through-every-screen) goes through every screen in a language as soon as it is offered. It finds English that was left behind and words that do not fit, and keeps a picture of each screen. A word that is the same as in English goes in `e2e/walk/same_words.py` with the reason, and a new language starts without any. No layout has a rule for one language: where words are longer, a button goes below the text beside it.

## Who reads it

- **Somebody who speaks it natively reads all of it** before its first release, in [a spreadsheet](#reading-it-in-a-spreadsheet) with the English, the translation, where it appears, and an empty column for a better one. They also click through a trial version, because a word can be right in a table and wrong on a button.
- **The same reader judges about ten texts each from two or more models.** The guide says what they thought, with the date. A bad result does not stop the language, because the interface and the names from sources work without a model. The guide then says so.

## Reading it in a spreadsheet

Nobody has to read TypeScript to read a translation. This makes `translations/nl.xlsx`, which Numbers, Excel, and LibreOffice open:

```bash
pnpm run translations nl
```

It has a row for every message in the browser, also those for what the server tells, one for each name and each sentence of the starter lists, and one for each text of the options page in Home Assistant. A new message is in it by itself. One with values has an example, and a row for each form that it has: "1 work" and "12 works", or with a Curator and without one. "Where" and "About" tell where it appears, from the folder of the message and the comment above it, or above the group that it is in, in `en.ts`. What nobody has read yet says "Not yet" and has a color, so a filter on "Read" shows only that.

**The reader** writes the whole text again under "Better one", or a remark about it, where it can be better. A row that is fine stays as it is, and a row that they did not read is deleted, because all others count as read. Then they save or export the spreadsheet as .xlsx.

**Whoever puts the answers back**, by hand or as an agent, starts with this:

```bash
pnpm run translations nl --answers <the spreadsheet>
```

1. It lists the rows with an answer, and marks the others as read in `docs/languages/read/nl.json`. A row that changed since the spreadsheet was made is not marked. Nor is one with an answer.
2. Put each answer in the `nl.ts`, the `nl.yaml`, or the `starter_lists.nl.toml` that its message names, or in the function that makes it, so that all of its forms are right. A word that changes everywhere changes in [`nl.md`](nl.md) too.
3. Run the command with the same spreadsheet again. Answers that were put in as they were written count as read now. What was worded otherwise stays unread, for the next spreadsheet.
4. Commit the file with what was read, together with the changes.

**A message counts as unread again when its English or its translation changes**, or when it moves to another folder or gets another name. What it only quotes, such as why something failed, has a row of its own and does not count.

The command never writes over a spreadsheet with answers. What messages have as examples follows from the types of their values. `scripts/translations/examples.mjs` has better ones where that reads badly. When a message fails with one of its examples, the command names it and leaves that row out.

## When it is released

- **Only when all of it is there.** A language is not offered in Settings with a part missing, and there is no trial label for it.
- **Nobody is switched to it.** It appears in the list in Settings, and the changelog says so. Only a new installation starts in the language of Home Assistant.
- **It is never taken away again,** because somebody's wall is in it.

What Artwall has already follows by itself. Starter entries that still have their original name get the new one, for which the release brings an upgrade step of the catalog. Works that were matched before get the names of their sources with an order for translations.

## Later releases

New sentences do not wait for a reader. They are released as Claude translated them, and are marked as not read yet in [the spreadsheet](#reading-it-in-a-spreadsheet) until somebody has read them. The app does not show that, and the changelog names the languages that have such sentences. Dutch is the exception: the owner of the project reads all of it before each release.
