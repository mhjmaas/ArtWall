# Changelog

## Unreleased

Added:

- A misspelled word in the search field finds what is spelled like it: "renour" finds the works of
  Renoir, on the wall and in the filters. A word that is spelled right finds only itself.

## 0.6.1

Fixed:

- With many works, the style, description, and Curator's notes of a translated artwork no longer
  come seconds after the rest of its label.

## 0.6.0

Added:

- Artwall speaks Dutch too. Choose it under "Language" in Settings, for everybody who uses this
  Artwall. Every open page follows at once, and so do the styles and tags that Artwall brings.
  Titles and descriptions without a Dutch text show in English. Nothing changes until somebody
  chooses it.
- The Curator writes in the language that you chose: the descriptions and notes of new art, and
  its suggestions for the lists. It reads Wikipedia in that language first. A description in
  another language from a sidecar file, or one that you typed, stays, and gets a translation.
- A work that the Curator curates gets its title and the name of its artist in your language:
  from a source, from the title of your file, or translated by the Curator, and the edit form
  tells which.
- After you switch to another language, the Curator can translate the works that you had before,
  with one press under "Language" in Settings: titles, descriptions, and notes, the names of
  artists, and your styles, tags, and collections. It goes on in the background, and never changes
  what you typed. Without a model, Artwall offers to fetch the titles and artists that your sources
  know. **Curate these** in the menu can do the same for only the works on the wall.
- The Curator's page, the menu, and the ledge of the wall tell how far translating is, and what did
  not work afterwards. You can look at those works on the wall, and have them tried again.
- Translations stay right by themselves: when a work gets another match, the Curator translates
  its texts in your other language again.
- **Translate again** under "Language" has the Curator make its translations again, such as after
  you connected a better model. What you typed and what your sources gave stays, and each text
  stays until the new one is there.
- **Translate to Dutch** in the Curator's notes on a work has the Curator translate its title,
  description, and notes, with the names that it lacks. What you typed stays.
- When Artwall is not in English, **Test the model** also has the Curator's model translate a
  made-up text, and shows both, so that you can tell whether it writes well. It only advises.
- The first-time setup of a new Artwall asks for the language first. The language of Home
  Assistant is chosen already, or that of the browser when Home Assistant is in English. An
  Artwall that you had before stays in English.
- A sidecar file can tell which language it is in, with a line such as `"language": "nl"`. Its
  title, artist, description, tags, and collections then count as Dutch.
- A search finds a work by its title and the names of its artist in every language that Artwall
  has for them. When the name on the screen does not have the words, the filters and the
  suggestions in the edit form show the one that does below it.
- When a tag of yours gets the same name as another one because Artwall is in another language,
  the filters and the wall tell them apart by their name in the other language. The lists in
  Settings offer to combine them, or to keep both. Styles and collections have the same.
- The edit form tells when a title or a description is in another language than Artwall, as in
  "Wikidata, in English". What you type is saved in your language, and the other text stays.
  When you empty a title that is wrong, the one in the other language comes back.
- What you use of a result in "Look it up", or of the details of another work, comes in every
  language that it has, and never replaces what you typed in the other one. A title or a
  description that a source only has in English says "In English". Museums that only know
  English titles are searched with the English title of your work, and a line says so.
- The lists in Settings say "In English" below a name that has none in the language you chose.
- When you type another name for an artist, the edit form asks whether it is the same artist.
  With one press, all of their works get the name, or two artists of your art become one.
  Leave the question alone to change only this work, as before.

Changed:

- Pages make room for each other instead of taking each other's place at once. When you open
  Settings, the Curator's page, or a picture to add, the art steps aside, and it comes back when
  you return. After the first-time setup, your art comes in for the first time.
- A click on the map below the wall glides along to that place. When you drag along the map, the
  wall follows smoothly, and shows some of the art that you pass.
- Names are in one order everywhere: names that start with a number come first on the wall too,
  "Naïve Art" comes before "Natural History" in the lists, and "Artist unknown" and "No style
  yet" are last in the filters when those are sorted from A to Z.
- The titles in the filters are also found by a title and an artist together, such as "Rembrandt
  night watch".
- When something on the wall, in the filters, or on an artwork's page could not be loaded or
  saved, Artwall says why when it knows, and not only the number of the error. When looking
  through your art folder fails for a reason that only the system knows, it points to its log.
- A style, tag, or collection that cannot be saved as you typed it stays in its field, with
  what is wrong right under it.
- The Curator's notes on a label have two parts now: what the Curator wrote, and below a line
  what Artwall tells itself, such as why a match is not confirmed. Notes from before come
  apart too.
- When the Curator gives up on a work after three tries, its notes stay, with the reason below
  them until it succeeds. Before, the reason took their place.
- The options of the app in Home Assistant are in Dutch for whoever uses Home Assistant in
  Dutch.
- Collections whose names only differ in capitals are one collection now, as styles and tags
  were already. Each name is spelled the same on every artwork: as you did, or else as most
  artworks had it.
- An artist is spelled the same on every artwork too. Correcting the capitals of a name on one
  artwork corrects it on all of the artist's works. Another name still changes only that work.
- Two artists in your art become one when a source knows that they are the same person, such as
  Rembrandt and Rembrandt van Rijn. The names that you typed stay. When that happens while you
  save an artwork or add a picture, Artwall says so.
- Artwall understands names and titles in English, Dutch, German, French, Spanish, and
  Italian. A follower, a copy, or the workshop of Rembrandt is not Rembrandt in any of them,
  "Pieter Bruegel de Oude" and "Pieter Bruegel the Elder" are the same artist, and
  "anoniem" and "unbekannt" are nobody.
- Without a match, the Curator now translates a title from your file that is in another
  language, also when Artwall is in English: `Claude Monet - Seerosen.jpg` shows as "Water
  Lilies". The name of an artist comes from Wikidata when only one artist there has it. A title
  that is only the name of a file stays, and so does everything that you typed.
- Artwall finds more works whose file has a title in another language than the source, and it
  compares artists by all of their names. A title that the Curator translated never counts as
  the title of your work.
- Renaming a style, tag, or collection is instant, also with a large collection of art.

Fixed:

- The Curator's model no longer hears notes from before you marked a folder as AI images or
  other pictures, when they name that folder or an artist who is only there.
- A tag or collection that you took off an artwork no longer comes back after you rename it or
  combine it with another one.
- "Favorites" no longer breaks in the middle of the word in the narrow column of the matches.
- Going to the next or previous artwork quickly after you saved one, or took it out of your
  favorites, no longer opens that one again when it does not match the filters any more. The
  arrow shows a turning ring while it waits for the wall.
- A picture that you mark as an AI image or Other while the Curator works no longer goes to its
  model from then on, and neither does the name of a folder that you mark so.

## 0.5.2

Changed:

- Pressing an artist, style, collection, or tag on an artwork's label now zooms out to the
  wall, and then the art rearranges as it does for filters.
- The Curator's page and "Watch it work" in the first-time setup go on smoothly from one
  work to the next: pictures fade into each other, and "Also at work" and "Just done" move
  as queues.

Fixed:

- Opening an artwork right after scrolling the wall keeps its address, so reloading and
  going back lead to that artwork again.
- The Curator's page no longer makes room for a moment each time a work is done.
- Going through the first-time setup quickly no longer jumps back to an earlier step.

## 0.5.1

Added:

- Delete a whole work from **File details**, after a confirmation. Every present image and matching sidecar goes, also when the same picture is in several folders. Pictures already sent to Frame TVs stay on the TVs.
- Confirmation dialogs now glide in and out with their dark backdrop, including **Start over**. Deleting a work uses the wall's zoom-out transition.

## 0.5.0

Added:

- Add a picture from Artwall itself, with the plus beside **Random work**, from the menu on a
  phone, or by dropping a file anywhere on the wall. An empty wall offers it too. When
  Artwall can only read your art, it says so first, and what to allow. Choose a folder,
  fill in what you know or look it up, and it hangs on the wall at once. Your file is saved
  as it is, named after the artist and the title, and never takes the place of another one.
- Make a folder while you add a picture, or choose an empty one, and say what it holds: art,
  AI images, or something else. So the first picture of all can be added in Artwall too.
- Crop a picture to 16:9 while you add it, so that it fills your Frame. Zoom and move it with
  the mouse, your fingers, or the keyboard. The crop is saved as a new JPEG, without the date
  and location of a photo.
- A large picture that takes a moment to show has its mat on the Frame from the start, with a
  window in the shape of the picture. For a TIFF, a line cuts that window while it is sent.
- Adding gets through a connection that drops and a restart of Artwall: it tries again by
  itself, and shows how far your picture is. When a folder is gone, a disk is full, or your
  drive is not connected, it says which, and keeps all that you filled in.
- Leaving a picture halfway asks before your crop or what you filled in is lost. When the
  page goes away by itself, as with Home Assistant's sidebar, the next **Add a picture** on
  the same device offers to go on with it, for a day.
- A picture that is on your wall already is never added twice: Artwall shows you the work, and
  you can add a crop of it. The file of a missing work brings that work back, with its
  details, favorite, and notes, and it does not become art because of its new folder.
- When a picture that you add hangs already in another file, such as a smaller one or a
  crop, Artwall says **You may have this already** and shows that work. You can open it,
  take over its details, or just go on. While it is still checking, it says so. For this
  Artwall looks at all your art once, in the background. With a large collection on a
  network drive that can take hours, and until then it only recognizes what it has looked
  at.
- Start without any art: the first-time setup offers to add your first picture, and notices
  art that you copy meanwhile. If you connect a model, the Curator starts by itself with the
  first work of art that you add.
- The wall opens where you left it on that device, also after you closed the browser or
  looked at something else in Home Assistant. The logo now glides back along the wall to
  the start, and on a phone **Back to the start** in the menu does the same.

Changed:

- A work that does not have the shape of the TV starts with a mat when you send it: the one
  it has on that Frame, or else the last one that you sent there, or else Shadowbox in
  Polar. You can still choose another, or none.
- **Kind** is the first thing in the form with details, with **Art**, **AI image**, and
  **Other** to press. The one that a picture has from its folder is paler, and pressing your
  own choice again goes back to it.
- An AI image or another picture without an artist no longer says **Artist unknown** on its
  page.
- Artwall is no longer marked as experimental in Home Assistant.
- Dates, times, and numbers look the same in every browser: the day comes first, and times
  have 24 hours.
- A number after the year in a file name, as in `Gustav Klimt - The Kiss (1908) (2).jpg`,
  no longer keeps Artwall from reading the year.

Fixed:

- One picture of more than about 179 million pixels no longer keeps Artwall from finding
  any art. It hangs without a thumbnail, because Artwall cannot open it.
- On the Curator's page, long titles under **Also at work** no longer run off the label.
- The time left on the Curator's page no longer counts the time that the Curator stood still.
  After a pause, or when you marked the next folder hours later, it could say weeks.

## 0.4.0

Changed:

- Artwall looks a work up in your sources before it asks the Curator, which starts from
  what was found. So the Curator asks its model less often for each work.
- When the Curator chooses a tag or a collection that is not in your lists, Artwall leaves
  it out and saves the rest, and it shortens a description that is too long after a whole
  sentence, instead of having the Curator try again.
- Once WikiArt was asked as often as it allows in an hour, the Curator goes on without it.
  Only a work that still needs WikiArt then, mostly because it has no confirmed match,
  waits until WikiArt can be asked again.
- The Curator no longer asks WikiArt for a description of a work that another source has.
  That took many requests and hardly ever found one.
- The Curator's log keeps the last 100 tasks instead of 50.

Fixed:

- When WikiArt itself says that its limit is reached, Artwall understands that, and tries
  again after 15 minutes.
- In Home Assistant on an iPhone or an iPad, Artwall reaches the bottom of the screen. An
  empty dark bar was below the ledge.

## 0.3.1

New:

- While you type an artist in the edit form, Artwall also suggests artists of your art
  whose names are spelled in another way: "Asselyn" finds "Jan Asselijn".

Changed:

- The label grows into the panel with the mats when you choose one, and back when the
  panel closes, as it does for the edit form.

Fixed:

- The Curator keeps one name for an artist that sources spell in different ways, so that
  Jan Asselijn, Jan Asselyn, and Jan ASSELIJN do not become three artists. Names that your
  art has twice already stay as they are.
- In Home Assistant, Artwall fits the screen in Safari on an iPad. The ledge was partly
  below it.

## 0.3.0

New:

- The Curator can search the web for works that none of your sources has, such as sketches
  and prints. It is off until you set it up under Metadata sources, with a free key of
  Tavily or the address of your own SearXNG.
- Artwall also looks up works in the Rijksmuseum and the Cleveland Museum of Art.
- Artwall reads the artist, title, and year from file names such as
  `Gustav Klimt - The Kiss (1908).jpg`, when enough of your files have such a name. You
  can switch it on or off under Folders in Settings.
- The same picture in several folders hangs on the wall once, with one set of details and
  one favorite. Its label lists all its places.
- Art that disappears for a while, such as when a drive is not connected, gets its
  favorite and details back when it returns. The menu tells how many works are missing,
  and can remove them for good.
- "Match not confirmed" on a label marks a work whose match Artwall could not confirm by
  its picture. You can find these works with the filters.
- The menu is shorter. It tells what the Curator does, and you can pause it there. Rescan
  art is a small button now, until your art needs it.
- Random work takes you along the wall to the work, and then zooms in on it. Click
  anywhere or press Escape to go straight there.
- The art rearranges itself when you group the wall by something else, pick filters, or
  search: works glide to their new places, and others leave and come in at the sides.
- The filters slide up from behind the ledge and back down, and the art on the wall makes
  room for them as they do.
- Artwall has a logo. It is painted at the start of the wall and moves away with the art,
  and it is in the corner or on the ledge of other pages, in the browser's tab, and in
  Home Assistant.

Changed:

- The Curator chooses a style and tags for every work, also when it finds no match. It
  also finds more matches, and asks a source again that did not answer.
- New art hangs once you are done copying it, and a picture that is only half copied waits
  until the rest is there.
- Artwall setup is called Settings now. Its cards stay where they are when you open
  another part, and on a phone or a small tablet it shows one part at a time.
- The metadata sources are a part of Settings, and no longer in the menu. They are
  grouped by when Artwall asks them, and each opens for what there is to set. Limits, keys
  and your contact address are saved as you change them.
- Reloading Settings stays at the part that was open.
- The steps of the first-time setup slide in, and their card glides to its new height, as in
  Settings.
- Messages fade in and out, such as when nothing matches your search, and stay up while you type on.
- Choose Light, Dark, or Auto under Appearance in the menu. It was called Lights before.

Fixed:

- Turning the mouse wheel moves the wall exactly as far as it should.
- The wall moves more smoothly in Safari. It shows small pictures in small places, which
  Artwall makes from the thumbnails that it has.
- On the way to a random work the wall also keeps moving while Artwall is busy.

## 0.2.0

New:

- Group the wall by style, artist, year, tag, or collection, and not only by folder.
  Choose it in the menu.
- Start over in Artwall setup empties the catalog, without installing the app again. Your
  art stays, and your settings and keys too, unless you choose otherwise.
- Artwall recognizes many more works by comparing pictures, also when yours was cropped
  or framed. It no longer takes another version of a painting for the same one.
- The documentation tells three ways to bring your art to Home Assistant.

Fixed:

- The wall shows up on a slow connection while the Curator is busy.
- The wall is no longer empty in Safari after you close an artwork.
- The Curator's pictures and the small Frames have the right shape.

## 0.1.0

The first version that you can install. From here on, an update keeps your catalog and
your settings.
