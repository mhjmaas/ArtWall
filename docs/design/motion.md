# Motion

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

## Durations

Frames settle in 350ms and controls change in 150ms.

## Opening and closing an artwork

Opening an artwork from the wall zooms in on it in 800ms: its frame grows from its place into the middle while the wall moves with it like a camera, so the artworks around it go off at the sides, and its label grows out of the side towards it and fades in as it comes. Open filters go down behind the ledge meanwhile, in the time that they always take, while the zoom starts from the wall as it hangs above them. A sheet uncovers the artwork as it goes.

Closing zooms out the same way, a moment after the label has started to shrink back into that side and fade, to the wall at the zoom level it had; when the artwork that was open is not on that part of the wall, the wall comes back with it in the middle. Deleting a work uses this same zoom-out as leaving adding, so its frame recedes into the wall before the wall returns.

Opening an artwork from its address brings its frame closer in 600ms, while its label is there to read at once.

## Sections on a label

"File details" and "Curator's notes" open and close in 300ms: the height of the label glides while their words fade.

## The artwork before or after

Going on to the artwork before or after slides the row along the wall in turn, in about 800ms: the label drifts the same way and fades out, then the one beside glides into the middle and the one in the middle to the side in 600ms, starting gently, and the new label drifts in and fades in as the artwork arrives.

## Back to the start

The logo on the ledge, and "Back to the start" in the menu of a phone, glide the wall back to its start as on a trip to [a random work](#a-random-work): in 0.7 to 1.65 seconds, and of a long way only the first and the last part go by. A click, Enter, Space, or Escape on the way goes there at once. The Home key always does.

## Along the map

A press on the wall's map glides the wall to that place as [back to the start](#back-to-the-start), in 0.7 to 1.65 seconds, and the marker goes along. Another press on the map goes on from where the wall is. A press on the wall, Enter, Space, or Escape goes there at once.

Pointing at another part fades in the section name above the strip in 150ms. The position changes without animation. Leaving the map brings the current section back. Reduced motion leaves out the fade.

On a drag, the marker stays under the hand and the wall goes after it: each 90ms it comes two thirds of the way closer, so it slows down gently once the hand stops. It is never more than three quarters of a screen behind, and what is further away goes by unseen, because on a large wall every pixel of the map is many screens. The wheel takes over at any time. The keys of the map have no motion.

While dragging, the wall loads what it passes with one request at a time, at most every 80ms, and everything once it rests.

## A random work

A random work is a trip along the wall in about 2.7 seconds: the wall glides until the work hangs in the middle, and then zooms in on it. It starts slowly, is fastest halfway, and slows down again, and the zoom starts as gently as the wall stopped. From another artwork it zooms out first, and all of it takes about 3 seconds, because the wall starts to glide before the zoom has quite ended.

The wall glides all the way when the work is at most four screens away. Of a longer way only the first and the last part go by, hung directly after each other as one unbroken wall, so a trip takes as long on a wall of any length and nobody sees what is left out. The marker on the wall's map goes all the way meanwhile.

The browser moves the plaster and the art by itself, so that they go on evenly while the page is busy, except for the moment in which the zoom before it still ends. The light on the wall stays where it is in the room. A work that is on the screen already needs no gliding. Any press on the way goes straight to the work.

## The edit form

Opening the form makes room for it in 550ms: the artworks at both sides go off the screen while the one in the middle glides to its place beside the form. The label grows into the form as one card: its words fade out first, the fields fade in once there is room, and the buttons under it move down with its foot as they fade out. The ledge stays in front, changes at once, and can be pressed meanwhile. Closing the form does all of it the other way round.

## Adding a picture

Until a picture hangs on the Frame, its mat is blank. The window in it fades in over 300ms, and so does the picture. From a picture that fits, the mat slides off in 500ms. When it takes longer than 400ms, a band of daylight passes over the mat every 3.2 seconds, which reduced motion leaves out. The line that cuts the window follows how much is sent, 250ms behind.

Between a whole picture and a crop, the picture glides between its mat and the whole Frame in 500ms, while the rest of it fades in or out on the wall in 300ms. While cropping, "Start over" takes 350ms, a double click or a double tap 250ms, and the buttons and the keys 150ms. The picture follows a drag, a pinch, the wheel, and the slider at once.

Between the two steps, the Frame glides to its other place and size in 550ms while the label grows into the card with the details, as for [the edit form](#the-edit-form), and back the same way. What a crop leaves out on the wall fades out first, and on the way back comes last. The form and the list of folders grow into each other in the same way and time.

Once the picture is added, the form becomes the label of the work in 550ms, as when the form or the panel with the mats closes: the card shrinks to the size of the label, the fields fade out first, and the words of the label fade in. The buttons under it come up with its foot and fade in. The card that tells that the picture was added comes last, because it is the news: it rises 28px and fades in, from 440ms on, in another 440ms. On the way back to the wall it goes down again and fades out in 220ms, while the label shrinks. Meanwhile the frame takes the shape of the picture, which grows out of its mat and is never stretched. The page waits for the picture of the work first, for at most 1.5 seconds.

Leaving without adding it steps back to the wall as [closing an artwork](#opening-and-closing-an-artwork) does, in the same 800ms. The picture has no place there, so the Frame shrinks where it hangs and fades out, after the card has shrunk back into its side.

## The panel with the mats

The label grows into the panel with the mats, and back, in the same way and time. The artworks at both sides stay there and make room, while the frame takes the shape of the Frame's screen and the artwork glides within it in its own shape. The panel waits up to 250ms for its mats, so that it grows to its full height at once.

## Looking details up

The lookup comes in from the right side of the screen in the same time, while the artwork and the form glide over to make room for it, and goes back there when it closes. Where it takes the form's place, it passes over the form, which fades.

## Stepping closer or back

Stepping closer or back lets the artworks and headings glide from their old places in 350ms, while new ones fade in and those without room fade out.

## The filter drawer

The filter drawer pushes the art up as it rises from behind the ledge, and lets it down again as it goes back, in 450ms each way: the artworks and the words on the wall glide to where the lower or the whole wall hangs them, starting gently, and keep pace with the drawer. The ledge stays in front and changes at once. The drawer is closed as soon as it starts to go, and opening it, closing it, or searching on the way goes on from where everything is. A sheet rises and goes in the same time, over a wall that stands still.

## Another hang

Grouping the wall by something else, picking filters, and searching rearrange the art in 600ms: works that stay glide to their new places, passing each other, while the rest leaves past the nearest side of the screen and new works come in from there, neighbors 35ms after each other. The old headings fade out in 150ms and the new ones fade in once the art is well on its way.

What hung before stays up while the new wall loads, for at most 700ms, and then makes room for the words about loading. Typing rearranges the art once it pauses for 200ms, and another change on the way goes on from where every work is.

The artist, the style, a collection, or a tag on an artwork's label does the same to the wall that the artwork hangs on: it zooms out as [on the way to a random work](#a-random-work), in about 0.8 seconds, and then the art rearranges, with the artwork that was open among it. Any press on the way leaves out the rest of the zoom. An artwork that does not hang on the wall behind it, such as one opened by its address with filters that leave it out, zooms out to the new wall at once.

## Words that come and go

What an empty wall says fades in over 350ms, 250ms after the art starts to go, and stays up while more letters match nothing either. It fades out in 250ms as the art comes back. Notices by the ledge, the words over the wall while a file is dragged over it, what Artwall says after each try while it can only read the art folder, and what the filter drawer and the lookup say when they find nothing or something went wrong, fade in over 350ms at once. Words about loading wait 400ms first (`appearing.css`).

## Another mat

Another mat moves in around the artwork in 500ms.

## The menu

The menu grows out of the middle of its button in 200ms, from nine tenths of its size and 8px lower, and shrinks back into it in 130ms. It is closed as soon as it starts to go: presses reach what is under it, and pressing the button opens it again.

## Settings

In Settings the label of a part stays, and only its words move. Choosing another part has the ink in the menu glide to its row in 250ms, while the new words drift in 20px and fade in within 300ms: from below for a part further down in the menu, and from above for one further up. The foot of the label glides to its new height in the same time. Only what is drawn glides, with the buttons at the foot: the label has its new height at once, because Safari jerks words that move in a label whose height changes.

A level deeper comes 44px from the right in 350ms, and the way up from the left, also between the menu and its parts where one level shows at a time. Nothing waits for that. Settings itself opens and closes as [every page](#from-page-to-page) does.

## From page to page

Settings, the Curator's page, the first-time setup, and adding a picture hang on the same wall as the art. So the wall and the ledge stay, the ledge changes at once, and only what hangs there makes room for what is next (`pageTurn.ts`). It goes the same way with the browser's Back and Forward.

**What leaves:**

- **Art on the wall**, and the artworks beside an open one, step aside: each past the nearest side of the screen in 450ms, neighbors 35ms after each other.
- **An open artwork, or a picture that is added,** steps aside in the same way when it waits behind Settings. When it closes, it recedes instead: it shrinks to six tenths and fades out in the same time.
- **Labels** sink 8px and fade out in 150ms. The words on the wall, and a menu or a panel that was open, only fade.

**What comes:**

- **Art** comes in from the sides from 100ms on, once the labels are mostly gone, in the same 450ms.
- **An artwork or a picture that opens** comes closer in 600ms, from six tenths of its size, and fades in.
- **Labels** rise 20px and fade in from 180ms on, in 360ms, behind the art that leaves. Words on the wall fade in from 250ms on, in 350ms.

What has to load first comes in once it is there. The logo stays when both pages have it in the same place. What comes can be pressed on its way: a part of Settings, or an artwork.

**After the first-time setup** the art comes in for the first time, so it takes 1 second, with neighbors 70ms after each other. It waits beside the screen until its pictures are there, for at most 600ms.

Between the wall and an artwork is [the zoom](#opening-and-closing-an-artwork), and a picture that was not added [leaves for the wall](#adding-a-picture) with it. So does an artwork that does not hang on the wall: its frame shrinks where it hangs and fades out, while the wall comes back. "Start over" has no motion, because the page loads anew.

## The first-time setup

The steps of the first-time setup go on in the same way: what a step sets up comes 44px from the right on the way on and from the left on the way back, while the label glides to its new height. The label hangs in the middle there, so its top glides too, with the words in it. The question beside it fades out where it was in 150ms, and then the next one fades in within 250ms.

## The Curator at work

A work that is done stays on the Curator's page until the next one takes its place and its picture is there, for at most 700ms, so that nothing makes room for a moment and takes it back. Then the next picture fades in over the last one in its own frame, which fades out once it is mostly covered, in 500ms together. The words on the label fade out in 150ms, and then the next ones fade in within 250ms.

"Also at work" and "Just done" move as the queues they are, in 350ms. Under "Also at work" the first row goes up and fades out as its work comes on the label, the others follow, and a new one comes in from below. Under "Just done" a new one comes in at the top, the others go down, and the last one goes out at the bottom. One that leaves from the middle fades out where it is. In the first-time setup, the latest work glides to the works beside it.

A new step fades in where the current one was, which goes down, or the older ones up, in 350ms. The bars glide to their new width in the same time, and the numbers just change.

The cards glide to another height in 300ms, and what is below or above them goes along: when there are more or fewer works, when a notice comes, and when the Curator stops. Another change on the way goes on from where everything is, and nothing moves when the page opens.

Translating goes on in the same way, from one work to the next, and from the names of an order to its works.

## Light and dark

Changing the light fades the whole screen once in 400ms, like dimming a room, and the art does not change.

## Confirmation dialogs

`QuestionDialog` enters in 200ms with a slight rise and scale, while its backdrop fades in over the same time. Keeping, cancelling, or confirming plays the reverse animation before the action runs. Dialogs anchored over a card's foot fade only in opacity, so their measured place does not move. Reduced motion removes the duration.

## Reduced motion

The durations and the frame's lift are tokens that become zero under `prefers-reduced-motion`.

## The first scan

During the first scan the shadows of passing frames drift by themselves, slowly and for as long as it lasts.
