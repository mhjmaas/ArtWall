# One artwork

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

## Placing it

`frontend/src/features/detail/detail.css` places the artwork of the detail page and its label.

- **Side by side**, from 1200px wide and 640px high: the label is 21% of the window, from 336 to 420px, and starts at the top of the frame. 54px separates everything that hangs here, and the artwork leaves 44px free at each edge, where the previous and next artworks hang partly in view. They are as high as the artwork between them, each in its own shape and frame. The page does not scroll. A label with more words than fit scrolls by itself, with a shade at its foot, and the actions below it stay in view.
- **Stacked**, in smaller windows: the label hangs 26px below the artwork and the page scrolls above a ledge that stays. Both are at most 56rem wide, and the artwork at most 65% of the window's height, so it is always seen whole.

## Label

On the detail page, `ArtworkLabel` reads like a museum label: title, artist, year, style, description, collections, tags. For art, a missing artist reads "Artist unknown". Anything else that is missing leaves no gap, and neither does the artist of an AI image or another picture. Collections are underlined links to the wall. The artist and the tags are links too, with a fainter line, and tags are small. "File details" at its foot opens the facts about the file, with a list of its places instead of the file and folder when there are identical ones, "(missing)" after one that is gone. Its **Delete** action asks for confirmation, names every image and matching sidecar that will go, and returns to the wall after the whole work is deleted; beside the fold, "Edit", with a pencil, opens the form. It reads "Add details" for art without an artist. "Curator's notes" above it opens what the Curator did, with the curation status at the other end in 600. "Unable to match" is filled with ink, because it waits for the user. "Match not confirmed" stands in the soft color on a line of its own under the status.

## Editing

`DetailsCard` takes the label's place. From 1200px wide and 640px high the form is 440px wide, 34px beside the artwork, with no neighbors. The artwork stays in the middle of the wall, as high as it hung beside its label, so that it only moves to the side, and it is smaller only when the form needs the width. The form has its own place in the middle. It scrolls by itself when it does not fit. Its foot has the number of changes, "Cancel", and "Save details", and the ledge has only "Wall", which asks first, and the position. In smaller windows the artwork is 300px wide above the form, or 168px on phones, and the ledge has nothing but "Cancel", the number of changes, and "Save details".

- **Field** (`EditField`): a small bold label above the control, and at the other end, in the soft color, where the value came from: "Your file", "You", "Curator", or the name of a source, which links to its page about the artwork. A field that nobody filled in has nothing there. A problem stands under the control in bold, whose border is 3px then. Problems never use color.
- **Controls** (`.edit-input`): at least 44px high with a `field` ground and a thin `field-line` border, which becomes ink with the focus. Text is at least 16px, so phones do not zoom in. Fields that only take what is in a list have a small triangle (`.select-field`), and so does every select in the app, with square edges in place of the browser's own look.
- **The order:** the kind, the title with the year beside it, the artist and the style side by side, the description, the tags, and the collections. Below 640px wide, the style is under the artist. Every kind of picture has all of them.
- **Kind** (`KindField`) is one choice of three in a border (`MarkChoice`, shared), as wide as the form and 44px high: "Art", "AI image", and "Other". What follows the folder is on `label-line`, with "Its folder" where the origins are. What the user chose is filled with ink, and pressing it again has it follow the folder.
- **Suggestions** (`SuggestField`) open in a list under the field while typing, up to 50, those that start with the words first. The arrow keys move through them, and the field keeps the focus. Style shows all of its list when it is pressed, because only those will do.
- **Tags and collections** (`NamesField`) are ink tags in the field, each with a cross that takes it off. The list ends with "Add tag “…”" for a new one.
- **Unsaved changes:** every way out asks "Leave without saving?" over a dimmed page, with "Discard" and, as the main button, "Keep editing". The question covers the foot of the card, or is a small label above the ledge where there is none. The second click of a double click does not answer it. Only closing the tab shows the browser's own question. Keys and swipes do not go on to another artwork.
- **Edits from before:** when the page went away without saving, the form opens with "Go on with your changes?" in the same place, with "Drop them" and, as the main button, "Go on". A field that was changed elsewhere since then has a row under it like a found value, with what is stored now, "Changed since your edit. Saving replaces it with yours.", and "Use".
- **After saving** the label returns, with "Details saved." under it in 600. A failed save says why in bold at the foot of the form, or above the ledge, and everything typed stays.

## Lookup

"Look it up" at the top of the form searches the metadata sources. From 1200px wide and 640px high, `LookupPanel` hangs beside the form: the artwork, the form (400 to 440px), and the results (344 to 384px), 34px apart, with the artwork still in the middle. In smaller windows it takes the form's place, with only "Back" on the ledge, and picking a result leads back to the form.

- **Results** (`ResultRow`): a 92x52px picture, cropped because it is only there to recognize the artwork, then the title on at most three lines, the artist and year, and "See it at" with the name of the source, which opens its own page in a new tab. Without a picture the place reads "No picture". The one that was picked is filled with ink.
- **Status:** one small line tells what to do or which source is still searching. A source that failed is named in bold with its reason. Results of one source stay together, in search order.
- **Found values** (`FoundRows`) hang right under their field on `note`, a pale green ground, with "Use". After that the whole field lights up in `note-strong`, which fades in 1.6 seconds, and the line reads "From" and the source behind a check mark, with "Undo", and the origin above the field makes room for it. A long description scrolls. A style that is not in the list says so. Found tags are links with a plus, the first 12 and then all.
- **Fill box** (`FillBox`): first in bold whether the form has anything of the result yet, "Nothing filled in yet.", "Nothing of this result filled in yet." when another one filled something, or "4 fields filled in from Museum.", and after filling in "Not saved yet.", unless the foot of the form beside it tells that. Then how many values differ, "Fill the 4 empty fields" as the main button, "Use everything found", and the link "Undo all" once there is more than one to undo. It stays at the foot of the results, or at the top of the form in smaller windows.
- **Sources** opens Settings at the metadata sources, over the form, which waits behind it. The way back reads "Back to editing".
