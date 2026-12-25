# Sending and Frames

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

## Sending

"Send to Frame" is the main action for an artwork: an ink button with the red dot, 52px high beside the label and 48px on the ledge. Below 768px wide it reads "Send" there. When the Frame shows the artwork already, it reads "Send again".

With several Frames (`StartSending`) the button names the favorite one, "Send to" at 14px above "Living Room Frame", and a chevron of 48px stands at its side behind a thin line. The favorite artwork is then its heart alone. Below 768px the button still reads "Send". The chevron opens `FrameChoice`, a label 8px above the button and as wide as the artwork's label, or like the menu above the ledge: each Frame has a row of 60px with a small picture of it (`FrameScreen`), its name, and what it shows or that it does not answer. The favorite is filled with ink and has the star. Choosing a row makes that Frame the favorite and closes the panel. It does not send. Escape and a press beside it change nothing (`usePopup`, which the menu uses too).

`SendPanel` takes the label's place. "Send to Frame", or the name of the Frame where there is one, is its title. Under it are the mats, four to a row, each with its name and a 44px sample, first the types and then the colors. They are radio buttons, and the chosen one has an ink outline 2px away. A real TV has more colors than names fit for: past 8 they stand six to a row without names, and the name of the chosen one is beside "Color". A mat whose width nobody measured says that it may look different on the TV. Choosing a color while there is no mat also chooses one. "Cancel" and "Send now" are at its foot, or alone on the ledge while the panel hangs below the artwork. On a phone on its side the panel hangs beside the artwork.

The artwork itself is the preview. It hangs in the Frame's 16:9 shape while the panel is open, whole, with the mat around it and a fine light line as the mat's cut edge. Without a mat the rest of the screen is black, as on the TV. Cancel brings back its own shape. A mat that was sent stays on view.

After a send the label returns, with "Now on the Living Room Frame." under it in 600. The red dot, 13px, is by the lower right corner of the artwork's frame for as long as a Frame shows it, 12px away on its page and 7px on the wall. From 900px wide the ledge of the wall has a small picture of what the favorite Frame shows, which opens that artwork. While it sends, the mat cannot change. A failure keeps the panel and the mat, says what is wrong and what to do in a box like that of a connection, with "Check its address" where that helps, and "Send now" becomes "Try again". Without a Frame, a note says that none is connected yet, and the main button is "Connect your Frame", without the dot. It leads to Settings and back to the artwork, with the mat still chosen. Escape closes the panel before it leaves the artwork, and going on to another artwork closes it too.

## Frames in Settings

`FrameStep` connects one Frame, in the first-time setup and as long as there is none. A picture of the TV, 300px wide, shows what the TV does: dark, with its question "Allow Artwall to connect?", "Ready for your art", or the work that is on it. On phones it is only there while it has something to show. Beside it are the address and, once connected, the name. The connection box below tells how far it is: "Not connected yet", "Looking for your Frame…", "Found 50" The Frame" with "Connect" as a filled button, "Look at your TV" with "Stop", and "Connected". What is wrong has an ink border and the way to try again.

`FramesPanel` shows all Frames as tiles, four to a row or two on phones: a small picture of the Frame with what it shows and the red dot, its name, and whether it is connected. The open one has an ink outline 4px away. The favorite has a star after its name, only when there are several. The last tile adds a Frame. Below are the settings of the open one, saved as they are made: address and name, the connection, the favorite, "Show a work", how many works stay, and removing it, which asks in a box what becomes of the works.

`StarIcon` marks the favorite Frame and nothing else. The heart is for a favorite artwork.
