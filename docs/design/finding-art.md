# Finding art

Part of the [design system](../../DESIGN.md), which has the tokens and the rules that hold everywhere.

## Filter drawer

`FilterDrawer` rises from behind the ledge with the Filters button, or as soon as the search field is used. It is 46% of the window's height, from 330 to 424px, and the wall above it hangs lower and shows the results of every choice. Below 640px wide or high it is a sheet that covers the wall, and "Show N works" tells the result. Back closes it.

**Closing it.** "Show N works" is the main way. The cross, "Close filters", stands at the right end of the title bar behind a thin line, or in the top right corner of a sheet, where it stays while the tabs scroll. A click on the wall beside the pictures closes the drawer too, and the wall itself does not change under the pointer. A click on a picture opens it. Escape closes the drawer as well.

- **Tabs** stand at the left, 212px wide, and in a row at the top of a narrow sheet. Each has its number of options. A kind of filter is one entry in the list of tabs.
- **Matches** (`MatchList`) is the first tab while there are words in the search field. Each kind with a match has a column of at least 204px, or 240px for the collections, whose names have a picture before them and an icon after them, side by side, or below each other on a narrow sheet: a heading with the number of matches, and up to seven rows of 42px, or 48px for touch: first those with the words on the screen, and among those the largest first. "All 23" goes on to the kind's own tab. Titles have twice the room and open their artwork. Choosing an option clears the words and goes on in the list of its kind, with the keyboard back in the field.
- **A name in another language** (`OtherName`) stands small and soft below the name on the screen, when that one lacks the words: "The Night Watch" below "De Nachtwacht". Both names then take one line, so that the row stays as high as the others. A screen reader hears it after the name. The suggestions in the edit form have it too.
- **Two options with one name**, when the translation of a tag is the name of another, have the same line: "harbour" below the one "haven", and nothing below the other, which has no other name. It is there without words in the search field too, and one line does both when words are typed. When nothing tells them apart, as with two artists called Jan Brueghel, only their number of works differs. In any other case a name has no line below it.
- **Options** (`OptionList`) are rows of 44px, or 48px on a sheet: a checkbox, a cover, the name on at most two lines, and the count in the whole catalog. They fill columns of at least 244px that go on sideways, with the next one showing at the edge, or a single column that goes down. Only options near the screen are in the page. The list is one stop for Tab, and the arrow keys move inside it.
- **Covers** are 46x28px. Beside the pictures of lookup results, they are the one place where art is cropped. They load after all artwork on the wall, two at a time.
- **Favorites** stands above the collections, under a line of its own, with a heart.
- **Saved searches** have a magnifier before their count. Nothing else names the source of a collection.
- **Folders** (`FolderBrowser`) open level by level in columns side by side, and one level at a time on a narrow sheet. A folder around a selected one has a dash in its box. Everything inside a selected one has a pale tick, under "All included".
- **Order:** the most works first, or by name, in the order that the groups on the wall have: signs, numbers by their size, and then letters, without regard to capitals and accents. "Artist unknown" and "No style yet" come last there. While there are words, what has them on the screen comes first in either order.
- **Actions** are text links at the top right: the order, "Save as collection", and "Clear". A question, such as the name of a collection, takes their place.
- **On-screen keyboard:** the ledge and the drawer move up above it. The Filters button does not focus the field on touch screens, so the keyboard appears only for typing.

## Filter token

`FilterTokens` are the filters that are on, as small ink tags with a cross that takes them off. The tag is 32px high and its target 44px. They stand in the search field before the words. What does not fit is counted, as in "+3", or "5 filters" when none fits, and that lists all of them in the drawer. "Not translated" is a filter that no tab offers: only [the Curator's page](curator.md#translating-works) leads to the works that could not be translated. A collection cannot keep it, because its works change by themselves.
