# Adding art

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

It always starts with "Add a picture": the plus on [the ledge](ledge-and-menu.md), the first button of the menu where that stands alone, and the main button of [an empty wall](wall.md). Each opens the device's own way to choose one file, and lists only the formats that scans find. Choosing one opens the page, which has an address of its own. Closing the choice without a file changes nothing. All of them, and dropping a file, go through one way in (`useAdding`).

### In the first-time setup

Adding has no step of its own there. The setup keeps its seven, and starting over opens the same ones, but for the language when the settings stay. What they say follows from what there is (`useArtFound`):

| The folders | Question | Label |
| --- | --- | --- |
| A scan is done, and no art is there, also when it was there before | "Your art folder is empty" | "Start with your first picture" (`FirstPicture`) |
| The only picture was added in Artwall | "Your first picture hangs" | The folders to mark, with the link "Add another picture" under them |
| Any other art | "Which folders hold art?" | The folders to mark |

- **The two ways to a first picture** are rows with a line above each: "From this device", with "Add a picture" as the main button, and "From your art folder", with "No pictures yet". On phones the button is below its words, as wide as the label. Under them, on `note`: "**Did you expect art here?** Check that the drive with your art is connected before you add anything." Artwall cannot tell an empty folder from a drive that is away.
- **When the scan failed**, such as for an art root that is not there, nothing says that it is empty, and nothing offers adding.
- **Copied art** changes the step by itself, in place. A choice of a file that is open then still counts.
- **From step 1, everything leads back to it**: "Add picture", "Cancel", Escape, Back, and "Back to the setup", which takes the place of "Wall" on the ledge.
- **A picture in the art root itself** marks no folder, so the words under "Your first picture hangs" are "You can change what it is on its own page, or add another picture."

Without any picture, the last step is called "Your wall is ready", also with a model. The row "Art" says "No pictures yet", and "Add a picture" is the main button, beside "Go to the wall". Choosing a file there finishes the setup, and the rest is as from the wall. With a model it says "The Curator starts with the first work of art that you add.", and without one "Add your first picture now, or do it later from the wall."

### Dropping a file

A file can be dropped anywhere on the wall, also on the ledge, and goes on as a chosen one does. The parts are in `features/adding/dropping/`.

- **While a file is over the wall**, that fades to 5% (`DropWords`), with a line of 3px in ink 18px from its edge, and in wall lettering "Drop it to add it to your wall", with "One picture at a time: JPEG, PNG, WebP, TIFF, GIF, or BMP." under it. The ledge stays as it is. The words go when the pointer leaves the window, with Escape, and when the browser tells nothing more for 2 seconds.
- **Several files at once** add nothing. A notice by the ledge says "Artwall adds one picture at a time. Drop just one."
- **A folder, text, a link, or a picture from a page** adds nothing and says nothing.
- **On step 1**, a dropped file takes the place of the picture, and everything starts anew. When a crop or details would be lost, "Leave without adding it?" comes first. After a file that was refused, it is the same as "Choose another". No words show there while a file is over the page.
- **With a picture from before**, "Go on with it?" comes first. After "Drop it" the dropped file is there at once, and "Go on" forgets it.
- **Everywhere else**, and while a question is open, dropping a file does nothing. The browser never shows it by itself.

### When Artwall can only read the art folder

"Add a picture" stays wherever it is. A press on it, or a dropped file, leads to a page in the place of step 1 (`ReadOnlyPage`), with an empty Frame. Nothing is sent.

- The heading is "Artwall can only read your art folder", with "It cannot add pictures until it may write there as well." under it.
- Softly under that: "Give the user that runs Artwall permission to write in the folder. In Docker, also take “read_only” or “readonly” away from the art folder, and start Artwall again." In Home Assistant the second sentence is "In Home Assistant, switch **Read-only** off for the storage with your art, and start Artwall again."
- "Try again" is the main button, beside "Cancel". It looks again, and then opens the choice of a file, or goes on with the file that was dropped or the picture from before. When nothing changed, the words fade in anew and are read out again. Without an answer, the first sentence is "Artwall does not answer. Check that it is running and that this device is on your network."

## Step 1, the picture

`AddingPage` hangs the picture on a Frame of 16:9, in the black finish, with a label that starts with "Your picture". Under that is the choice between "Whole picture" and "Crop to 16:9", side by side (`.segments`). Every picture starts whole. The picture shows from the user's device as soon as the browser can draw it, and is sent to Artwall meanwhile, which nothing shows.

| The whole picture | On the Frame | On the label |
| --- | --- | --- |
| Does not fit 16:9 | With the mat that the send panel starts with on the favorite Frame, or Shadowbox in Polar without a Frame or while its mats are not known | "Nothing is cut off. On the Frame it starts with a mat around it." |
| Does not fit, and the TV lists no mats | On black | "Nothing is cut off. Your Frame offers no mats, so the rest of its screen stays black." |
| Fits, so a crop would lose at most 2% | Without a mat, with thin black lines at two sides | "It fits the Frame, so it needs no mat." |

A whole picture below 1920 wide and below 1080 high gets a note on `note`: "It has 800 × 600 pixels, and the Frame shows 3,840 × 2,160. It can look soft there." It never blocks.

### Until the picture hangs

The Frame starts with the mat that it will have, as a blank board, so nothing jumps when the picture comes. The parts are in `features/adding/arriving/`. A Frame without mats, and a crop from before, wait on black.

- **The window:** the browser often knows how large a picture is before it can draw it. The window is then cut in that shape, in the place that the picture gets, with the board a little darker behind it. The picture fades in over it.
- **A picture that fits:** the mat slides off to the sides, until the picture fills the Frame.
- **A longer wait:** after 400ms the label says "Getting your picture ready…", and a soft band of daylight passes over the mat, again and again. No percentage, because the browser tells none.
- **While a preview is needed**, how much is sent is known. A line of 2px in ink then goes around the window from its top left corner, as the knife that cuts it, with a pale edge that keeps it in view on a dark mat. Once all is sent, the window opens. The shape is what the TIFF itself tells, or 16:9 when it does not.

### Cropping

The parts are in `features/adding/crop/`. The Frame stands still, and the user moves and zooms the picture behind it. The rest of the picture is at 30% on the wall around the Frame. It goes on behind the label and the ledge, or ends at the label where that hangs under the Frame. Nothing is drawn on the picture. The crop always fills the Frame: moving and zooming stop at the edges of the picture.

The first crop is the widest one, from the middle. It is kept while the user goes to "Whole picture" and back, or to the second step and back.

| | Mouse or trackpad | Touch | Keyboard, on the Frame | On the label |
| --- | --- | --- | --- | --- |
| **Move** | Drag | Drag with one finger | Arrow keys, by 3% of the Frame, and with Shift by 15%. The right arrow shows more of the right side | |
| **Zoom** | The wheel or a pinch, at the pointer | Pinch with two fingers, at the point between them | `+`, `=`, and `-`, by 10% | A slider with equal steps for equal factors, whose arrow keys go by 10%, and "Zoom out" and "Zoom in", by 25% |
| **Zoom in on a spot** | Double click, to 2 times, and again back to the widest | Double tap, the same | | |
| **Start over** | | | `0` | "Start over", pale while there is nothing to undo |

- **Limits:** from 1 to 4 times the widest crop, but never below 16 × 9 pixels. For a picture that is narrower or lower than that, "Crop to 16:9" is pale and cannot be chosen.
- **The page** does not scroll or zoom while the pointer or the fingers are on the picture, which includes the faint rest. Keys with Ctrl, Alt, or Command stay the browser's.
- **The Frame** takes the keys once it has the focus. It is an `application` for screen readers, which would else keep the arrow keys for themselves, with the name "The crop. Arrow keys move it, plus and minus zoom, 0 starts over." The slider says how far, such as "2.0 times".

**On the label**, how much is left, in bold, which is read out when it changes. It is the nearest of these:

| Left | Words |
| --- | --- |
| Below 7.5% | Only a small part of the picture is left. |
| To a third | Only a tenth, a fifth, a quarter, or a third of the picture is left. |
| Above that | Two fifths, Half, Three fifths, Two thirds, Three quarters, Four fifths, or Nine tenths of the picture is left. |
| Above 94% | Nearly all of the picture is left. |
| Above 98.5% | All of the picture is left. |

Under it, in the soft color, what to do: "Drag the picture up or down, or zoom in." for a tall picture at its widest, "Drag the picture left or right, or zoom in." for a wide one, "Zoom in to crop it closer." for one of 16:9, and "Drag the picture to move it." once it is zoomed in.

Two notes come on `note` at the end, and never block: "This crop has 1,008 × 567 pixels, and the Frame shows 3,840 × 2,160. It can look soft there." below 1920 × 1080, and "This picture moves. The crop is a still of its first image."

### Places and sizes

The Frame has the same place and size for every picture, and the label only grows at its foot. `adding.css` has the sizes.

- **Side by side**, from 1200px wide and 640px high: the Frame is 56% of the window's width, or 56% of the wall's height if that is less. The label starts at its top, 54px beside it, and is 336 to 400px wide. "Cancel" and the main button are at its foot (`CardFoot`), and the ledge has "Wall" at the left and "Step 1 of 2" in the middle.
- **Stacked**, in smaller windows: the Frame is 86% of the width, up to 720px, and the label hangs under it, up to 720px wide. "Cancel" and the main button are on the ledge, with the step between them from 360px wide.
- **A phone on its side:** the label hangs beside the Frame, 316px wide, and the buttons are on the ledge. The Frame stays in view while a long label scrolls.

### A picture that the browser cannot show

Only Safari shows a TIFF. The page finds out by trying, and not by which browser it is. A picture that is stored on its side, in another format than JPEG, waits for the preview as well, because not every browser turns it. If it was cropped before that, the crop starts over, and saving it says "This picture was on its side while you cropped it. Go back and crop it again." The label then says "Sending your picture, 62%" while the window in the mat is cut, or above a 6px bar where there is no mat. Once it is sent, that is "Making a preview…". Under it stands "This browser cannot show a TIFF, so Artwall makes a preview of it first." While no answer comes, the first line is "Artwall does not answer. Trying again…". The preview then takes its place.

### On to the second step

"Next" is the main button, pale until there is a picture to see. "Back" returns to it, and keeps what was chosen in both steps.

### A picture that Artwall had before

`KnownNote` stands under the choice, on `note` and as a status, so that it is read out. It comes when all of the picture has arrived. The parts are in `features/adding/known/`.

| The very same file | Words | What can be done |
| --- | --- | --- |
| Hangs, and is kept whole | **This picture is on your wall already** Artwall does not add it twice. You can add a crop of it. | "Open the work" takes the place of "Next". What is said of the mat is left out |
| Hangs, and is cropped | **This picture is on your wall already** The crop hangs beside it, as a work of its own. | "Next", and "Open it" at the work |
| Is of a missing work, and is kept whole | **Artwall knows this picture** It was missing. Adding it brings the work back, with everything known about it. And when it is so: Its folder, “Mauritshuis”, is not there now. | "Next" |
| Is of a missing work, and is cropped | Nothing | "Next" |

A work that hangs is shown under a thin line, with its picture at 92 × 52px, cut to fit, its title, the artist and year, and the folder. "Open the work" and "Open it" lead to its page, and ask first when a crop or details would be lost.

A crop of a work that hangs can also take over its details, with "Use its details" before "Open it".

**The same picture in another file** gets a note of its own (`AlikeNote`), also on `note` and as a status: **You may have this already** You can add this one too, as a work of its own. Under it are at most three works, the closest first, each under a thin line and shown as above.

- It never blocks and asks nothing. Once "Add picture" is pressed, it does not come any more.
- **While Artwall is looking**, a quiet line in `--surface-soft` stands in its place, without `note`: "Checking whether you have this already…" It fades in only after 2 seconds, so with a small collection it hardly ever shows. The note takes its place. When nothing is found, it only fades out: Artwall can miss a work, so it never says that there is none.
- **"Use its details"** fills in the title, artist, year, style, and description of that work, and adds its tags and collections. What the work does not have stays. A value that is the same already gets the origin of the work too, but a tag or collection that is there stays as it is. The fields light up as after a lookup, and tell where the value came from: "From Wikidata", "From the Curator", "From you", or "From your file". The kind, the favorite, and the notes do not come along.
- **"Undo"** takes its place, and brings back what was there before. What the user changed since stays. A double click does not undo it.
- With several works, the others only have "Open it" until it is undone. A work that has nothing more than the form has no button either.
- "Open it" asks first when a crop or details would be lost.

In the second step the same stands above the first field. Both can come and go while the user types there. The field that the user is in then stays where it is, and the page or the card scrolls along.

### Leaving

"Cancel", "Wall", Escape, and Back lead to the wall as it was, and let go of the picture. They do so at once when nothing was changed, and in the second step too. What only came from the picture is no change, and neither is the folder.

Otherwise "Leave without adding it?" comes first (`features/adding/leaving/`), over a dimmed page, as for [unsaved edits](artwork.md). It covers the foot of the card, or is a small label above the ledge where there is none. "Stay" is the main button, and "Leave" stands beside it. Escape stays.

| What would be lost | Under it |
| --- | --- |
| A crop | "Your crop is not kept." |
| A detail that was typed, cleared, or found, a tag, a collection, or the kind | "What you filled in is not kept." |
| "Add picture" was pressed, and the picture is still being sent | "It has not arrived yet." |

With both a crop and details, it tells of the step that shows. Below 360px wide, the second line is left out. While the question is open, the picture goes on being sent, but it is only saved after "Stay". Once it is being saved, nothing asks. Closing the tab shows the browser's own question, while there is something to lose.

### Going on later

When the page went away by itself, the next "Add a picture" opens the page where it was, with everything as it was, and asks "Go on with it?" in the same place. Under it is when the picture was chosen (`chosenWhen.ts`): "You chose it just now.", "… 10 minutes ago.", "… 3 hours ago.", "… yesterday.", or "… 2 days ago." "Go on" is the main button. "Drop it" removes the picture, and opens the choice of a file. Leaving without an answer keeps it for the next time. Loading the page anew at its address asks the same. The form goes on in the language in which it was begun, also when Artwall is in another one by now.

While the server is asked for the picture, and when it is gone by the time of the answer, the page has an empty Frame (`ChoosePage`). The label then says "Choose the picture that you want to add.", with "Choose a picture" as the main button. While Artwall does not answer, it says "Artwall does not answer. Trying again…", and the button is there too. Where only the address led there, it goes on to the wall instead, or to the first-time setup, unless Artwall does not answer.

## Step 2, where it goes and what it is

`WorkPage` keeps the picture on the same Frame as step 1, with the same mat, or black where there is none. A crop fills it. Only its size and place change, and it is never larger than in step 1. The picture gets a frame of its own shape once it is added. `adding-work.css` has the sizes.

- **Side by side**, from 1200px wide and 640px high: the card "Details" is 440px wide, 34px beside the Frame, and up to 890px high in a window with room for that. A longer one scrolls. The Frame hangs as high as in step 1. With the lookup open the card is 400px wide, and the lookup 344px, 34px beside it. "Back" and "Add picture" are at the foot of the card.
- **Stacked**, in smaller windows: the Frame is 480px wide, or 280px on phones, above the card. The lookup takes the place of the card. The buttons are on the ledge.

On every screen the card starts with the folder, because that mostly tells the kind, which comes next. The details follow, and what the file is called is at the end, after a line.

### The details

The form is that of "Edit details" (`DetailsCard`), with the same fields, origins, and [lookup](artwork.md), and nothing has to be filled in. An empty title reads "No title yet", and an empty artist and year "Unknown".

- It starts empty, and with what the picture tells once that has arrived, as "Your file". That never replaces what the user typed meanwhile.
- For a missing work that comes back, it starts with what is stored instead, with its own origins, and that is no change either. A crop starts with what the picture tells.
- The languages are as in [an artwork's form](artwork.md#editing). What the user types is in the language of the form, and nobody knows that of what the file tells. The file is named after what is in the form, and is not renamed after a switch.
- "Back" keeps the details, the folder, and the kind.
- "Sources" in the lookup opens Settings over the page, which waits as it is.
- Escape closes the lookup or the list of folders first. Then it leaves the page, and does nothing while the picture is saved.

### The folder

**Folder** (`FolderField`) is the first field of the card: a button that looks like a select, with the path as in "By Style / Expressionism", "Your art folder itself" for the art root, or "Choose a folder" in the soft color. It starts with the folder where a missing work was, if that is still there, else the one folder that the wall is filtered to, else the last one that this device saved a picture in, if it is still there.

`FolderPicker` takes the place of the card on every screen, while the picture stays. The focus goes to "Find a folder", but not on a touch screen, and on the way back to the button.

- **A row** is at least 48px high, with the name, the number of works, or "Empty" when no artwork is in it or below it, and at its end the mark: where a folder has one of its own, and on the chosen one, which is filled with ink, what it has or follows. "No mark" when there is none. Folders inside another start 34px further.
- **Pressing** a folder chooses it, and opens it when it has folders inside. The arrow in front only opens and closes it. The up and down arrow keys move through the rows, and from the first one back to the search.
- **"Find a folder"** looks in all names, and shows under each where it is. "No folder is called “…”." when there is none.
- **"Use this folder"** takes it. "Cancel", which is "Back" on the ledge, and Escape change nothing.

### A new folder

"New folder", with a plus, is in the list once (`NewFolderEntry`): under the folder that is chosen, or under the art root while none is, and in line with its name. When a search or a closed folder hides that one, it is at the top. The arrow keys reach it too.

It opens a field, "Name of the new folder", with a cross beside it. Enter takes the name, as "Use this folder" does. Escape and the cross take only the field away. The name stays when another folder is chosen, and then the new one goes in there. An on-screen keyboard never hides the field or the words under it, which the server tells while the user types:

| Typed | Under the field |
| --- | --- |
| A good name, or nothing yet | "In “By Artist”. It is made when you add the picture.", or "In your art folder. …" for the art root |
| AC/DC | "It will be called “AC-DC”." |
| paul klee | "“Paul Klee” is there already, so the picture goes into that folder." |
| A name that scans skip | "Artwall skips folders with this name, so the picture would never hang. Choose another name." |
| ??? | "A folder cannot be called this. Use letters or numbers." |

The last two are in bold with a border of 3px, and "Use this folder" is pale. The folder is only made with the picture.

### What a new or empty folder holds

Under such a folder stands "A new folder. It is made when you add the picture." or "This folder is empty.", and then "What does this folder hold?" (`FolderHolds`) with the three choices of Settings (`MarkChoice`, shared), as wide as the card and 44px high. It takes the place of the field Kind, which would ask the same. For a missing work that comes back, Kind stays under it, because the work can have a kind of its own. The art root is no such folder.

| The folder | What is chosen | Under it |
| --- | --- | --- |
| Follows a mark around it | That one, on `label-line` | "As “By Artist”, the folder around it.", or "As the art folder, …" |
| Got another answer | That one, filled with ink. Pressing it again takes it back | "This marks the folder, as in Settings." |
| Nothing around it is marked | Nothing, and the user has to choose | "This counts for everything that you put in it later, too." |
| Was marked before | That mark, filled with ink | "It was marked before, and still is." |

### The kind, in a folder with artwork

The field is that of the [edit form](artwork.md), with what there is to say about it under it.

| The folder | The field | Under it |
| --- | --- | --- |
| Has or follows a mark | Its mark on `label-line`, with "Its folder" above it | "It is not art, so the Curator leaves it alone." for the other kinds, when the Curator has a model |
| Any, for a missing work from a folder of AI images or Other, when that wins over the mark | That one on `label-line`, with "Its earlier folder" above it | "An AI image, because of the folder it was in before. The Curator leaves it alone.", or "Not art, because of …". The second sentence only when the Curator has a model |
| No mark on it or around it | Nothing is chosen | "Nobody marked this folder yet, so say what this picture is.", and after choosing "This is for this picture alone. The folder stays without a mark." |

### Saved as

`SavedAs`, at the end of the card: the name that the file will get, as the server tells it while the user types, and "Your own file, unchanged, with 4,032 × 3,024 pixels." For a crop, the name ends in `.jpg`, with "A new JPEG of 3,024 × 1,701 pixels." and, for what the photo has of them, "The date and place of the photo are left out." When it gets a number: "Another picture in this folder has this name, so this one gets a number."

### Adding it

"Add picture" always works. A field that is not right goes first, with the words of the edit form. With something missing it goes there, one at a time: the field gets the focus and a border of 3px, with "Choose a folder first.", "Choose what this picture is. Nobody marked its folder yet.", or "Choose what this folder holds." in bold under it.

Then it reads "Saving…", the fields have pale borders, and nothing can be changed. Once the picture has arrived, leaving does not ask, and the work hangs all the same.

### Still on its way

Before "Add picture", nothing tells that the picture is being sent. After it, when the picture has not arrived yet:

- The foot says "Sending your picture, 62%" (`SendingWords`), and the line above it fills with ink, 6px high (`SendingBar`). In smaller windows that is the front edge of the ledge, 5px high, where only the ink shows.
- "Keep editing" takes the place of "Back", and is "Edit" below 360px wide. It goes back to the form, and the picture goes on being sent.
- While no answer comes, the words are "Artwall does not answer. Trying again…", or "No answer. Trying again…" below 640px wide. A screen reader hears each of these once, without the percentages.
- Once it has arrived, "Back" is there again, pale, and saving goes on by itself.

### Problems

A problem stands in bold by what it is about, and everything in the form stays. The foot or the ledge says "Not added yet.", and the button reads "Try again".

| About | Where | What |
| --- | --- | --- |
| The folder | Under "Folder", which has a border of 3px | It cannot be written to, is gone, its disk is full, or the whole art folder is empty |
| The file | Under "Saved as" | What Artwall knows about it changed since, it did not arrive, something in between refused its size, the answer got lost, or Artwall's own disk is full |

- Another folder takes a problem with the folder away, and leaves one with the file. A folder that is gone is not in the list any more.
- When the answer to saving got lost, the foot says "No answer yet.", because the work may hang already.
- After a press, the focus goes to the button of the folder or to the part "Saved as", which has the words as its description. When the picture fails while nobody waits for it, the focus stays and the words are an alert. So they are read out once.

## Where it ends

At the page of the work, in the place of the page for adding. A card of its own (`AddedCard`) tells that it was added. It hangs under "Send to Frame" and "Favorite", or under the label where those are on the ledge, 34px away instead of 14px, because it is about what the user did and not about the work. It asks nothing, so it dims nothing and needs no way to close it.

| What happened | Heading | Under it |
| --- | --- | --- |
| Added to a folder | Added to “Top 10” | "The Curator looks at it soon.", only when it waits for the Curator |
| Added to the art root | Added to your art folder | The same |
| A missing work returned | It is back, in “Top 10” | The same |
| The very same file | It was added already | After an answer that got lost: "Just before the connection dropped." |

Its outlined button "Add another picture" chooses the next one. The card makes room for the form and for the panel with the mats, and is there again after them, also once the work is sent, until the user goes on to another work.

"Wall" leads to where the work hangs. When the search or the filters leave it out, the wall is as it was.

## What is refused

It is told right after choosing, in the place of the words on the label, as an alert. The heading says what is wrong and the line under it what to do, and never in color.

| What | Heading | Under it |
| --- | --- | --- |
| HEIC or AVIF | Artwall cannot read HEIC | Save the picture as JPEG first, and choose it again. |
| No picture that Artwall reads | Artwall cannot read this file | Choose a JPEG, PNG, WebP, TIFF, GIF, or BMP. |
| Damaged, or not whole | This picture cannot be read | The file may be damaged. |
| More than 200 MB | This file has 240 MB | Artwall takes up to 200 MB. |
| More than 170 megapixels | This picture has 210 megapixels | Artwall takes up to 170. |
| Less than 500 MB would stay free | Artwall’s own disk is almost full | Make room on the disk where Artwall keeps its catalog, and try again. |
| The catalog has art and the art folder has none | Your art folder is empty now | Artwall knows the art that hung here, and finds none of it. Check that the drive with your art is connected, and try again. And softly: Until then it adds nothing, so that your picture does not end up in the wrong place. |
| It did not arrive | The picture did not arrive | Why, as far as the page knows |
| The user went on with a picture that then went | Artwall does not have this picture any more | Choose it again. What you filled in is still here. |

For the first five and the last, the name of the file follows in the soft color, the Frame is dark (`screen`), and "Choose another" is the main button. For the others the picture stays in view and "Try again" sends it again, and goes on to step 1. When it did not arrive, Artwall has tried for half a minute by itself.
