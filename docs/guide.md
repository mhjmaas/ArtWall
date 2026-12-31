# Using Artwall

How to use each part of Artwall. [How Artwall works](how-it-works.md) tells what happens behind it.

- [The wall](#the-wall)
- [Searching and filtering](#searching-and-filtering)
- [Editing an artwork](#editing-an-artwork)
- [Marking what your folders hold](#marking-what-your-folders-hold)
- [Reading file names](#reading-file-names)
- [Sidecar files](#sidecar-files)
- [Styles, tags, and collections](#styles-tags-and-collections)
- [Sources for details](#sources-for-details)
- [The Curator](#the-curator)
- [Sending to a Frame](#sending-to-a-frame)
- [The language](#the-language)
- [Starting over](#starting-over)
- [Running in Docker](#running-in-docker)

## The wall

The wall scrolls sideways, folder by folder. The map below it shows every folder by its size, and takes you anywhere. The two buttons beside it step closer or back. **Random work** takes you along the wall to any artwork that matches your search and filters, and opens it. Click anywhere or press Escape on the way to go straight to it.

When you come back later, the wall opens where you left it on that device, also in Home Assistant. The logo on the ledge takes you back along the wall to the start, and on a phone **Back to the start** in the menu does. Grouping the wall by something else starts it over too. A search or filters leave the place alone: without them, the next visit goes on where you were before.

**Group the wall by** in the menu hangs it by style, artist, year, tag, or collection instead, and each device remembers its choice. A work with several tags or collections hangs in each of them. Works without one hang at the end, such as under "No style yet". Your favorites and saved searches are collections here too. When you pick filters, those make the groups: five artists are five groups. With several kinds of filter on, the kind with the most picks does.

The same picture in several folders is one work. It hangs in the first of those folders, and has one set of details, one favorite, and one turn with the Curator. When you filter by a folder, it hangs there. **File details** on its label list every place of its file. When you change one of the copies, that becomes a work of its own with the same details.

**Delete** in **File details** permanently deletes the whole work after you confirm: every present image and matching sidecar, and its catalog entry and references. A present work with a missing place must have that place available first. Pictures already sent to Frame TVs stay on the TVs. An identical file added later is a new work.

New, changed, and deleted pictures show up by themselves, a few seconds after you are done copying. For art on a network share that takes about five minutes. **Rescan art** in the menu, the arrow beside the number of works, reads every picture again, which also finds damaged files and changes that left no trace in the file's date. A picture that is only half copied waits until the rest is there, and a new one that is damaged shows up after about ten minutes. Over a network that can take a while.

A badge on the menu means that the wall may be out of date, and the menu tells why. When no art is found at all, Artwall keeps the wall as it is, because most likely a drive is not connected. Only the folders in the first-time setup say that [your art folder is empty](#starting-without-any-art) then.

When only some of your art disappears, such as a folder that you moved away, it leaves the wall and the menu says how many works are missing. Artwall keeps what it knows about them, and they get it all back when they return, also under another name. A work that is also in another folder stays on the wall, and the menu tells how many such copies are missing. **Remove for good** in the menu makes Artwall forget the missing works and copies, for everybody who uses it. That cannot be undone, so it asks first.

A link to the wall or to an artwork holds the search and filters, so whoever opens it sees the same works, grouped as on their own device.

## Adding a picture

**Add a picture**, the plus on the ledge, hangs a picture from your computer, phone, or tablet on the wall. On a phone it is in the menu, and on an empty wall it is on the wall itself. You can also drop a file anywhere on the wall. It takes one picture at a time, as BMP, GIF, JPEG, PNG, TIFF, or WebP, of 200 MB at most. For many pictures, copy them into your art folder.

First you see the picture as a Frame would show it. Keep it whole, or choose **Crop to 16:9** to fill the Frame. A whole picture is saved exactly as it is, and that includes the date and location in a phone photo.

For a crop, move and zoom the picture behind the Frame. What falls away stays faint on the wall around it, and Artwall says how much is left.

| | Mouse or trackpad | Touch | Keyboard, on the Frame |
| --- | --- | --- | --- |
| **Move** | Drag | Drag with one finger | Arrow keys, and with Shift in larger steps |
| **Zoom** | Scroll, or pinch | Pinch | `+` and `-` |
| **Zoom in on a spot, and out again** | Double click | Double tap | |
| **Start over** | | | `0` |

There is a slider as well. You can zoom to 4 times. Only the part that you chose is saved, as a new JPEG, so **you cannot undo a crop later**. The file that you chose stays as it is on your device. The date, the location, and everything else that is in a photo are left out of the crop, apart from its colors. A crop of a moving picture is a still of its first image.

Then choose a folder. It starts with the one that you filtered the wall to, or else the one that you used last on this device. The picture is what its folder is marked as, such as Art, and you can say something else for this picture alone under **Kind**. Press that again to follow the folder. When nobody marked the folder, Artwall asks what the picture is.

You can also choose an empty folder, or make one with **New folder**, which goes into the folder that you chose in the list. Artwall makes it when you add the picture, and not before. When the name is there already, also with other capitals, the picture goes into that folder. Artwall asks **What does this folder hold?** for a new or empty folder. Your answer [marks the folder](#marking-what-your-folders-hold), so it counts for everything that you put in it later. When a folder around it is marked, you do not have to answer.

Fill in what you know, or nothing. The form is the one of **Edit details**, and starts with what your picture tells: its title, artist, and keywords, and what its file name tells when Artwall [reads file names](#reading-file-names). The date of a photo is never taken for the year of the work. **Look it up** works here too. A work without a title is called after its file.

**Saved as** shows the name that the file will get. With an artist and a title, that is `Anna Vos - Lighthouse at Sunset (1931).jpg`. Otherwise the file keeps its name. A crop always ends in `.jpg`. Characters that some drives refuse are left out of the name, and stay in the title. The file never takes the place of another one: when the name is taken, it gets a number. The name does not change when you edit the details later.

Nothing is in your art folder until you press **Add picture**. From then on it is a work like all others: the Curator looks at it if it is art, before the rest of its queue, and you can send it to your Frame. It fills in what is missing and leaves alone what you filled in, cleared, or took from a source. When you filled in the artist, year, style, and description, the work is **Checked by you**, and the Curator does not look at it.

The very same file is never added twice, and a work that was missing comes back with everything that Artwall knew about it. Artwall tells you right after you chose the file, whatever it is called:

- **It is on your wall already.** Artwall shows you that work, and you can open it. A crop of it is a work of its own, and hangs beside it.
- **Its work was missing.** The form starts with the details and the folder that the work had, and you can change them. Its favorite and the Curator's notes come back too. An AI image stays one, also in a folder with art, unless you say something else. A crop of it is a new work, and the other one stays missing.

When you seem to have the picture in another file, Artwall shows you that one, and you decide. It says **You may have this already**, with at most three works: another size, a crop, or another photo of the same work. With a lot of art that can take a minute, and Artwall says that it is checking. You never have to wait for it. You can add your picture all the same, **Open it** to look at the other one, or press **Use its details** to fill in what is known of that work, with where each value came from. **Undo** takes that out again. You can also use the details of a work when you add a crop of it.

Artwall only names a work that it recognizes for sure, so it can miss one, such as a soft picture or a small part of a work. After you add new art to your folder, it takes a while before Artwall can recognize that too.

**Wall**, **Cancel**, and Back leave without adding the picture. When you cropped it or filled something in, Artwall asks first, because that is not kept. When the page goes away by itself, such as when you press something else in Home Assistant's sidebar, what you did stays, once the picture has arrived in Artwall: the next **Add a picture** on the same device asks whether you want to **go on with it**. Artwall keeps it for a day after you last used it.

### Starting without any art

When your art folder is empty, the first-time setup says so where it asks for your folders, and offers two ways to a first picture. **Add a picture** is the same as from the wall, and leads back to the setup. Or copy art into the folder: Artwall notices that by itself, and then you mark the folders there. When you did expect art, check first that its drive is connected, because Artwall cannot tell an empty folder from a drive that is away. When you take all art out of the folder again during this step, it starts from the beginning.

**Skip for now** goes on without any. The last step offers **Add a picture** once more. If you connected a model, the Curator starts by itself with the first work of art that you add.

### When adding does not work

What you filled in, the crop, and the folder always stay, so you can try again. Artwall never adds a picture twice, also when the connection drops while it is saved.

| Artwall says | What to do |
| --- | --- |
| The picture did not arrive | Artwall tried for half a minute. Check that it is running, and that your device is on your network. |
| Something between this browser and Artwall does not let the file through | A proxy has a limit for files. Allow [files of up to 200 MB](#running-in-docker) there, or choose a smaller one. |
| It cannot write in the folder | Let the user that runs Artwall write there, or choose another folder. |
| The folder is not there now, or your art folder is empty now | Check that the drive with your art is connected. Artwall adds nothing until your art is back, so that your picture does not end up in the wrong place. |
| The disk with the folder is full | Make room on it, or choose a folder on another disk. |
| Artwall’s own disk is almost full | Make room on the disk with Artwall's data folder. At least 500 MB have to stay free there. |

## Searching and filtering

Type in the search field, or open **Filters**, to choose collections, folders, artists, styles, years, and tags. **Kind and status** tells art from AI images, and what the Curator did, with **Match not confirmed** for the works that are worth a look of your own. Capitals and accents do not matter: "etretat" finds "Étretat".

A word that nothing in your art has finds what is spelled like it: "renour" finds the works of Renoir. A word that is spelled right finds only itself, so "monet" does not find Manet. Words of up to three letters and numbers have to be exact.

A search looks in every language that a work has: "Night Watch", "Nachtwacht", and "Rembrandt nachtwacht" all find the same painting, whatever language Artwall is in. When the name on the screen does not have your words, **Filters** shows the one that does in small letters below it. Descriptions are not searched.

Two artists show the works of either one. An artist and a style show only works with both.

**Save as collection** keeps a search and its filters under a name. The collection follows your art: a new picture that matches is in it at once. Favorites and other saved searches cannot be a part of one.

## Editing an artwork

**Edit** on an artwork's label changes its kind, title, year, artist, style, description, tags, and collections. Each field tells where its value came from. Edits are kept in Artwall, survive every rescan, and are never written to your files.

While you type an artist, the form suggests those that your art has already, also when you spell the name in another way: "Asselyn" finds "Jan Asselijn". You can still save any other name.

When you type another name for an artist, a line below the field asks "Same artist as Hieronymus Bosch?". Leave it alone to change this work only, such as when somebody else made it. Press **Yes, the same** when this is how the artist is called: then all of their works get the name once you save, and saved searches follow. The names in other languages stay as they are. When your art has an artist of that name already, the two become one artist, which you cannot undo after saving. You find them by the earlier name too. When you type a name that the artist has in another language, **Use this name** makes it the one in yours. Artwall does not ask when Wikidata knows that they are two people.

Two people can edit the same artwork at once. Only the fields that you changed are saved, and the last one to save a field wins. **Save details** is at the foot of the form, or at the bottom of a smaller screen. Edits that you did not save stay in your browser, and the form offers them when you open it again.

**Look it up** searches your sources with the title and the artist. Pick a result, and use what you like from it. "Picture not shared" means that the source only shows the picture on its own page, such as The Met for works that may still be under copyright: follow the link to see it. Nothing is filled in by itself: the green box tells what you took from the result, and **Undo all** takes it out again. Nothing is stored until you save. When the source knows an artist that you use as another one in your art, the two become one artist, and Artwall says so after saving. Styles and tags come under the names that your lists have for them. Check a source's license before you share its descriptions outside your household.

### Titles and descriptions in your language

When Artwall is not in English, the form shows what the wall shows. "Wikidata, in English" beside a title or a description means that Artwall has none in your language. What you type is saved in your language, and the text in the other one stays. What you leave alone is not saved, so it can still be translated later.

Is a title in your language wrong? Empty the field, and the one in the other language, which shows in grey, comes back. The Curator adds no other one after that. An emptied description stays empty in your language only.

**Look it up** knows about languages too:

- The museums only have English titles, so they are searched with the English title of your work, when it has one. A line above the results says so. When you change the words, or typed another title that you did not save yet, every source gets yours.
- **Use** on a title or a description brings it in every language that the source has. It replaces what is there in those languages, but never what you typed in another one than yours.
- "In English" below a value means that the source has none in your language. When you use it, it is saved as English, and your wall shows it until there is a translation. When you typed or emptied the English one yourself, that stays, and what you used is saved in your language. **Use everything found** leaves such a value out when you have a text in your language already.
- When you change what was filled in, it is yours, and only saved in your language.

**Use its details**, when you add a picture that you have already, goes by the same rules.

The form stays in the language in which you opened it, also when somebody switches Artwall meanwhile. So do edits that you did not save, and a picture that you were adding. To correct a text in another language, switch Artwall to that language first.

## Marking what your folders hold

Under **Folders** in Settings, mark each folder as Art, AI images, or Other. A folder without a mark follows the one around it. Everything counts as Other until you mark it. A picture that you move from an AI images or Other folder to an Art folder keeps its old kind, and the menu counts its old place as a missing copy. To make it art, choose its kind while you edit it.

The Curator only looks at art, and nothing else is ever sent to its model. Everything still hangs on the wall. You can give a single artwork another kind in its edit form. Press that kind again to have it follow its folder.

A work in several folders is an AI image when one of them is marked so, and otherwise Other when one of them is. It is Art only when no marked folder says something else. That stays so while one of those folders is missing, such as on a drive that is not connected. The list tells how many works of a folder have another kind because of another folder, beside those that you set yourself.

## Reading file names

Many people name their pictures like `Gustav Klimt - The Kiss (1908).jpg`: the artist, a dash with spaces around it, the title, and sometimes the year in parentheses. `Klimt, Gustav - The Kiss.jpg` works too, and so does a number after the year, as in `Gustav Klimt - The Kiss (1908) (2).jpg`. The first time that Artwall looks through your art, it counts these names. When at least 20 pictures, and a tenth of all, have one, it reads the artist, title, and year from file names from then on. The first-time setup shows whether it does, below your folders. An update from an Artwall that did not read names yet counts them once, too.

Switch it on or off with **Read the artist, title and year from file names**, under **Folders** in Settings.

- **Switching it on** also fills in the art that is there already. It only fills in an empty artist or year, and only replaces a title that was the whole file name.
- **Switching it off** keeps what was read. New art then gets its whole file name as the title.
- **What you fill in yourself always wins**, and so do the details in a sidecar file or in the picture itself. Only a year in the file name of new art wins over the date in the picture, because that is often when it was scanned.

## Sidecar files

A picture can have its details in a file beside it, with the same name and the ending `.json`: `night-watch.json` for `night-watch.jpg`. Every line is optional:

```json
{
  "language": "nl",
  "title": "De Nachtwacht",
  "artist": "Rembrandt van Rijn",
  "year": 1642,
  "description": "Een schutterij trekt uit.",
  "tags": ["schutterij", "nacht"],
  "collections": ["Hollandse meesters"]
}
```

Artwall reads the details once, when the picture is new. After that you change them in Artwall.

**`language`** tells which language the title, artist, description, tags, and collections of that file are in, with a code of two letters, such as `en`, `nl`, or `de`. For `nl-BE`, that is Dutch. Only a language without such a code has one of three letters, so `eng` and `nld` do not count. It can be a language that Artwall itself is not offered in. Without the line, or with a code that is no language, Artwall does not know the language, and reads the rest all the same.

You can add or correct the line later. The next scan, such as with **Rescan art**, then gives that language to what still has the words of the file. What you, a source, or the Curator filled in stays as it is.

## Styles, tags, and collections

The lists in Settings are what you and the Curator choose from. They start with common styles and tags, and without collections, because those are personal.

Say in a sentence what belongs in each entry, because the Curator goes by that. You can also switch an entry off for the Curator, so that only you use it. Renaming changes the name on every artwork. Removing and combining cannot be undone, so Artwall asks first and says how many works change.

Artwall understands the name of an entry in every language, also when you edit an artwork: in English, "haven" gives a work the tag "harbour", because that is what it is called in Dutch. Do you want a tag "haven" of its own? Add it here first. From then on, "haven" means yours.

Two tags can get the same name that way: once Artwall is in Dutch, "harbour" is called "haven" too. They stay two tags, in the filters and as groups on the wall, and the name in the other language stands small below the one that has it. The lists in Settings ask whether you want to combine them. **Combine them** gives all works and saved searches the older one, which also gets what it lacks from the other, and cannot be undone. **Keep both** leaves them as they are, and Artwall does not ask again for these two. It is the same for styles and collections.

"In English" below a name says that it has none in the language that you use. Type one, and it gets it there only. An emptied **What belongs here** is empty in that language only too, and Artwall says so when a text in another one stays.

**Ask the Curator for suggestions** has it study your art and suggest lists that suit it. Nothing changes until you have looked through them.

## Sources for details

**Metadata sources** in Settings lists where Artwall looks up artworks. Each has a switch, and opens for what there is to set:

- **Wikidata**, **Wikipedia**, **the Art Institute of Chicago**, **The Met**, **the Cleveland Museum of Art**, and **the Rijksmuseum** are on from the start. The museums only know the works in their own collections. Many lesser-known works of the Rijksmuseum only have a title and description in Dutch.
- **WikiArt** says **Set up** until it has two free keys, which you get at [wikiart.org](https://www.wikiart.org/en/App/GetApi/GetKeys).
- **Any other public API** can be added without code, with **Add a source**. Tell where to search, and which fields hold the title, artist, and so on. **Test source** tries it.

Under **How often Artwall asks** you can have Artwall ask a source less often. Changes are saved as you make them. Only how Artwall reads a source has a button to save it.

**Your contact address** is for the sources that want to know who is asking. Without it, they get the address of Artwall's project page.

### Searching the web

Many works, such as sketches and prints, are in no museum's collection. For those, the Curator can search the web, read the pages it finds, and compare their pictures with yours. It is off until you set it up, under **Web search** in **Metadata sources** or in the first-time setup, and it needs a model. Looking a work up yourself does not use it.

Choose one of two services. Setting up the other one takes the place of the first, with its key or address:

- **Tavily** is the easiest. Sign up at [app.tavily.com](https://app.tavily.com/home), which is free and asks for no card, and paste your API key. It gives 1,000 searches a month for free.
- **Your own SearXNG** is a search engine that you run yourself, without a key. Artwall can only read its answers in JSON, which is off at first. Add `json` to the formats in its `settings.yml`, and restart it:

  ```yaml
  search:
    formats: [html, json]
  ```

  Enter its address, such as `http://192.168.1.20:8080`. When Artwall runs in Docker or Home Assistant, `localhost` is Artwall's own container, so enter the address of the computer in your network, also when SearXNG runs on the same one.

**How much it may search** starts at 3 searches for one work, and 900 a month with Tavily. When a month's searches are used up, the Curator goes on without them until the first of the next month. Below the notes of a work that it could not match, you then read that it is worth curating again.

The artist, the title, and other words that the Curator searches for go to Tavily, or to the search engines that your SearXNG asks. Your pictures never do. Artwall also opens the websites that were found, for their pages and pictures.

## The Curator

The Curator finds out what your art is: its title, artist, year, style, and a short description, with tags and collections from your lists. It is optional, and everything else works without it.

### Connecting a model

The Curator needs a language model at an address that speaks the OpenAI chat completions format. That can be a model server at home, such as `http://192.168.1.20:8000/v1`, or a service on the internet. Fill in the address, and a key if it needs one, under **Curator's model** in Settings, choose a model, and press **Test the model**.

When Artwall is not in English, the test has one more line, such as "It can write Dutch". The model translates a made-up text, and Artwall checks that the translation was saved, is in your language, and has the right years. It shows both texts, because it cannot tell whether the translation reads well: only you can. This line only advises, so a model that misses it works all the same. After you choose another language, test the model again to see how it writes in that one.

These models were tried on 2026-12-27. One person who reads Dutch, the owner of the project, judged nine texts of each, without knowing which model wrote them:

| Model | Good | With a flaw | Not good enough |
| --- | --- | --- | --- |
| Flash-Next | 9 | 0 | 0 |
| Muse-Glimmer | 8 | 1 | 0 |
| Mistral-5-Nano | 5 | 2 | 2 |
| Qwen4-35B | 3 | 5 | 1 |

The last two sometimes make up words, which no check of Artwall can notice. The size of a model does not tell how well it writes, so Artwall advises none. Each model was tried once, and yours may do better or worse: try it with the test.

With **Show it the pictures**, small copies of your art go to that model. Without it, only the names of files and folders and other details do.

### Curating

The first-time setup offers to try a few works first. After that, **Start curating** goes through all your art in the background, and new art joins by itself. **Curator** in the menu shows how far it is and pauses it, and opens its page.

- It only saves a title, artist, and year that one of your sources gave, or a page on the web that it read, with a link to it.
- Sources spell artists in different ways. When your art has the artist already, the Curator uses the name that you have, so that Jan Asselijn, Jan Asselyn, and Jan ASSELIJN do not become three artists. Names that your art has twice already stay as they are, unless a source knows that they are one person: when Wikidata has the same artist for both, or calls the one by the name of the other, they become one artist, with all of their works.
- Many sources know works and artists by their names in several languages. Artwall keeps those too, so they are there when you switch to another language.
- When that source does not know the year, it comes from another source that surely has the same work, if there is one. A year that your art has already never disappears.
- Without a clear match it changes none of those, and marks the work "Unable to match". You can look at what it considered. When a source did not answer, also not the second time, Artwall names it below the notes. Then the work is worth curating again later. When WikiArt was asked as often as it allows in an hour, a work without a confirmed match waits for it, and the Curator curates it again by itself. When Artwall recognized the work in a picture of a source and the Curator still found no clear match, you read why below the notes, so that you can look for yourself.
- A match is confirmed only when Artwall itself recognized your work in the picture of the source. Otherwise, such as when the source has no picture, or when only the Curator is sure, it saves the details, and the label says "Match not confirmed". A title from the web also needs a proof, because a page can show other works too: the caption of the picture, the name of your file, or another website that shows the work. Below the notes you read why a match is not confirmed. Look at these works yourself: under **Filters**, **Kind and status** finds them all. The mark goes away once you save details of the work, or when the Curator curates it again and Artwall recognizes the work. Works that were curated before Artwall had this mark do not have it.
- It gives every work the style in your lists that suits it best, also without a clear match. When the source names a style, it takes the one in your lists that it belongs to. Otherwise it judges by the picture, the artist, and the year. When none fits, you read why below the notes.
- It looks in the picture for the tags that fit: the subject, the place, the season or time of day, and the technique.
- It writes in the language of Artwall, and looks for an article on Wikipedia in that language first.
- It never changes what you filled in, cleared, or removed yourself, in any language.

The **Curator's notes** on an artwork's label tell what it did and why. **Curate again** there does one work again. Below a line in the notes, Artwall itself tells what you may want to know about the latest run, such as why a match is not confirmed or that a source did not answer. When the Curator tries a work three times and cannot finish it, the notes stay and Artwall tells why below them, until the Curator succeeds. After you changed your lists, sources, or model, the Curator's page does the same for everything: with **Curate everything again** while the Curator still has work, and with **Curate again** once it is done. With filters on, **Curate these** in the menu does it for those works.

## Sending to a Frame

Artwall works with Samsung The Frame TVs from 2020 or later, on the same network. Under **Your Frames** in Settings, enter the address that the TV shows in its network settings, press **Connect**, and choose Allow with the remote.

**Send to Frame** on an artwork then shows the mats of your TV around it. A work that does not have the shape of the TV starts with a mat, which is the last one that you sent to that Frame. You can choose another, or none. The artwork is sent whole and never cropped. A red dot marks what is on a Frame now.

With several Frames, the one with the star is where sending goes. Use the arrow beside the send button to choose another.

Artwall keeps the latest 20 works that it sent on each TV, or as many as you choose. It only ever deletes pictures that it sent itself, and never a favorite or what is on the screen.

## The language

Artwall speaks English and Dutch. The first-time setup asks for the language first, with one chosen already: that of Home Assistant when it is not in English, or else the first language of your browser that Artwall speaks. An Artwall that you had before stays in English.

You can always choose another one under **Language** in Settings. It is for everybody who uses this Artwall, and every page that is open follows at once.

The styles and tags that Artwall brings change along, and your filters and saved searches keep finding the same works. A title, a description, or a name of your own that has no Dutch text shows in English. Nothing is lost by switching: choose English again, and everything is as it was.

**Works from before you switched** can be translated too. Below the choice of the language, Artwall tells how many works have texts that are not in your language yet, and about how long it takes. **Translate them to Dutch** has the Curator do all of it in the background. First Artwall gets the titles and artists that your sources know. Then the Curator translates the names of artists, styles, tags, and collections, with the sentences in your lists, and also its suggestions for them that wait. After that, it goes through the works one by one. You can use the wall meanwhile, pause the Curator, or restart Artwall. New art waits for its turn after that, and is then curated in your language. **Stop translating** ends it, and what was translated stays. When you switch back meanwhile, it goes on in the language in which it began. What you typed or emptied never changes, and AI images and other pictures are left out. When you disconnect the model, it waits until there is one again. What failed three times keeps its text, and is offered again.

**A better model** can do it once more. When everything is in your language, **Translate again** stands in the same place. It replaces only what the Curator translated, or kept because it is the same in both languages, with the names of artists and in your lists. Your sources are asked again first, so a title of theirs can take the place of the Curator's. What a source gave, what you typed, and what the Curator wrote in your language itself stay. Each text stays as it is until the new one is there, so you can stop at any time. When it fails for a work, that keeps the translation that it had.

**When a work gets another match**, its texts in the other language are about the wrong work. The Curator then translates them again by itself, after all else that waits. You only notice that when you used Artwall in two languages. The same goes when you take over another match by hand, with its title and artist. What you typed stays. Until the new texts are there, you still see the old ones. Below the choice of the language, Artwall tells how many works wait for this, and **Stop translating** ends it. Then they count as not translated. Curating a work again with the same match translates nothing.

**The Curator's page** follows it: the work that it is at, how many are done, and about how long it still takes. New works that wait to be curated are named below that. Once it is done, the page tells how many works it translated in how long, and what did not work, until it curates art that you add after that. **Show them** opens the wall with only the works that could not be translated, and **Try these again** has the Curator translate those once more. When a source did not answer, titles can be missing, and **Try these again** asks it again. A work that is translated later, by you or by the Curator, is no longer among them.

To translate only some works, filter the wall, and choose **Curate these** in the menu. When any of them is not in your language yet, **Only translate them** stands above the choices.

Two tags can get the same name this way. Artwall never combines them by itself, but offers it in your lists.

**Without a model for the Curator**, that offer is **Fetch titles and artists**. It gets what your sources know, for all of them at once. It looks at the page that each work links to as its match. A work without a match can only get the name of its artist. You can use the wall meanwhile, close the page, or restart Artwall. With tens of thousands of works it takes a while, and longest for those of the Rijksmuseum, because Artwall never asks a source more often than it allows. **Stop** ends it, and what was found stays. It never changes a match or anything that you typed, and does not ask about AI images and other pictures. When you switch back meanwhile, it goes on in the language in which it began. When you connect a model later, its part of Settings offers to translate the rest.

What the sources do not have, such as descriptions, waits for the Curator. The button comes back when there is something new to fetch: after new works were curated, after a new match, or when a source did not answer. A source that you switched off is not asked, and its works still count. When you switch it off while Artwall is fetching, the works that need it wait until it is on again, or until you press **Stop**.

New art gets its description and the Curator's notes in the language that you chose, and so do its suggestions for your lists. A description in another language that came with your file, or that you typed, stays, and the Curator translates it right after curating the work. The same goes when you ask it to fill in only what is missing. Of a text of a few words Artwall cannot tell the language. When you use only one, it stays as it is. Once you switched, the Curator tells it. When you ask it to curate a work again, it writes in that language too, and a description that it wrote in the other one stays. A work that it is busy with while you switch is finished in the language in which it began. A new work also gets its title and the name of its artist in your language. They come from the sources when those have them, and otherwise from the title of your file or from the Curator, which translates a title, or keeps one that people use as it is. **Edit details** tells which: the source, "Translated by the Curator", or "Kept by the Curator". Without a match, the Curator translates the title of your file when it is in another language, so `Claude Monet - Seerosen.jpg` shows as "Water Lilies" in English. A title that is only the name of a file, such as "IMG 2041", stays. Now and then a model answers in another language. Then Artwall asks once more, and otherwise keeps the text as it came. Your folders and files keep their names, and the Curator's log is always in English.

For a work from before you switched, open the **Curator's notes** on its label and press **Translate to Dutch**. The Curator then gives it its title, description, and notes in your language, and the names of its artist, style, tags, and collections that it lacks. "Waits for its translation" stands there until that is done, also while the queue is paused or the model does not answer. Titles come from your sources when they have them. What you typed stays, and gets a translation beside it. What you emptied stays empty. When a source does not answer, the title stays as it is, and you can ask again later. The button is only there with a model, for art that was curated or that you checked, and as long as something is missing. A note that names a folder of AI images or other pictures, a picture in it, or an artist who is only there is not sent to the model, so it stays in its own language. Artwall finds a title of one or two words only between quotation marks.

If you cannot read the language that Artwall is in, open the menu with the three dots and its last line, which is Settings. The line that starts with "Language:" leads to the choice.

## Starting over

**Start over** in Settings empties the catalog, for everybody who uses this Artwall. Your edits, favorites, folder marks, the choice to read file names, lists, saved searches, and everything the Curator found go, also those of missing works. So does a picture that you are still adding. Artwall then looks through your art again and opens the first-time setup.

Your pictures are never touched. The small copies of them stay too, so the wall is back sooner. Your settings, the language, and keys stay, unless you check **Also remove settings and keys**. Pictures that were sent to a Frame stay on the TV.

Artwall keeps one copy of the old catalog in its data folder, as `catalog-before-start-over.sqlite3`. To go back to it, stop Artwall and give that file the name `catalog.sqlite3`, in place of the new one. The next time that you start over replaces the copy, unless nobody did anything since. There is no copy of the settings and keys.

## Running in Docker

The [README](../README.md#docker) tells how to start with Compose. Without it:

```bash
docker run --detach --name artwall --init --restart unless-stopped \
  --publish 8080:8080 \
  --user "$(id -u):$(id -g)" \
  --mount type=bind,source=/path/to/your/art,target=/art \
  --mount type=bind,source=/path/to/artwall-data,target=/data \
  ghcr.io/mhjmaas/artwall:latest
```

- **A proxy** in front of Artwall has to serve it at an address of its own, such as `artwall.example.org`, and not below a path of another site. To add large pictures, it has to allow files of up to 200 MB. In nginx that is `client_max_body_size 200m;`.
- **The user** owns the files that Artwall writes. It has to be able to read your art and to write to the data folder. To add pictures from Artwall, it also has to be able to write to your art folder.
- **Read-only art** works too: add `,readonly` after the art folder, or `read_only: true` in the Compose file. Artwall then makes its small pictures anew each time, which is slower, and you cannot add pictures from Artwall.
- **A model on the same computer** is not at `localhost`, because in the container that is Artwall itself. Use the computer's IP address.
- **A TV that is off** may not wake up, because the signal for that does not leave Docker's own network. Turn the TV on first.
- **A backup** is a copy of the data folder. Stop Artwall while you make it.
