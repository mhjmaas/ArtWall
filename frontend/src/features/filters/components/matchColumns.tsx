/** What the words find of every kind, as columns of the Matches tab. */

import CoverPicture from "./CoverPicture";
import {
  folderOptions,
  type Option,
} from "@/features/filters/lib/drawerOptions";
import { inOrder } from "@/lib/sortOrder";
import type {
  ListedKind,
  NamedKind,
} from "@/features/filters/lib/filterChoices";
import type { CollectionChoice } from "@/lib/filterOptions";
import { MATCH_LIMIT, type MatchColumn } from "./MatchList";
import OptionRow from "./OptionRow";
import OtherName from "@/components/OtherName";
import { onScreenFirst } from "@/lib/nameMatches";
import type { FilterWords } from "@/features/filters/messages";
import { reasonOf } from "@/lib/requestErrors";
import type { SharedMessages } from "@/lib/language/messages";
import { detailPath, isPlainLeftClick } from "@/lib/navigation/routing";
import type { OptionLists } from "@/features/filters/hooks/useOptionLists";
import type { TitleMatches } from "@/features/filters/hooks/useTitleMatches";
import type { FilterState } from "@/lib/wallState";

interface Matches {
  lists: OptionLists;
  titles: TitleMatches;
  filters: FilterState;
  /** Gives a title its `lang` when it is in another language. */
  langOf: (language: string) => string | undefined;
  words: FilterWords;
  sharedWords: SharedMessages;
  toggles: {
    favorites: () => void;
    collection: (collection: CollectionChoice) => void;
    folder: (folder: string) => void;
    name: (kind: NamedKind) => (name: string) => void;
  };
  onShowAll: (kind: ListedKind) => void;
  onOpenDetail: (artworkId: string) => void;
}

/** The options of one kind: those with the words on the screen first, and of those the
 * largest. */
function rowsOf<T>(
  options: Option<T>[],
  onToggle: (value: T) => void,
): MatchColumn["rows"] {
  return onScreenFirst(inOrder(options, "count"))
    .slice(0, MATCH_LIMIT)
    .map((option) => ({
      id: option.id,
      content: (focus) => (
        <OptionRow option={option} onToggle={onToggle} {...focus} />
      ),
    }));
}

/** Build a column for every kind that has matches. */
export function matchColumns({
  lists,
  titles,
  filters,
  langOf,
  words,
  sharedWords,
  toggles,
  onShowAll,
  onOpenDetail,
}: Matches): MatchColumn[] {
  const { favorites, collections } = lists;
  const favoriteRows = favorites ? rowsOf([favorites], toggles.favorites) : [];
  const titleColumn: MatchColumn = {
    title: words.matches.titles,
    total: titles.total,
    wide: true,
    error: titles.error && (
      <p role="alert" className="drawer-note">
        {words.matches.titlesNotLoaded(reasonOf(titles.error, sharedWords))}{" "}
        <button type="button" className="text-link" onClick={titles.reload}>
          {sharedWords.tryAgain}
        </button>
      </p>
    ),
    rows: titles.items.map(({ artwork, otherName }) => ({
      id: `title:${artwork.id}`,
      content: (focus) => (
        <a
          {...focus}
          className="option-choice option-link"
          href={detailPath(artwork.id, filters)}
          title={artwork.title}
          onClick={(event) => {
            if (isPlainLeftClick(event)) {
              event.preventDefault();
              onOpenDetail(artwork.id);
            }
          }}
        >
          <CoverPicture cover={artwork} />
          <span className="option-name">
            <span
              lang={langOf(artwork.title_language)}
              className={otherName ? "line-clamp-1" : "line-clamp-2"}
            >
              {artwork.title}
            </span>
            {otherName && <OtherName {...otherName} />}
          </span>
        </a>
      ),
    })),
  };
  /** A column with some of a kind, and the way to all of them. */
  const columnOf = (
    kind: ListedKind,
    total: number,
    rows: MatchColumn["rows"],
  ): MatchColumn => ({
    title: words.tabs.names[kind],
    total,
    rows,
    showAll: {
      name: words.matches.showAll(total, kind),
      run: () => onShowAll(kind),
    },
  });
  const columns = [
    columnOf(
      "artists",
      lists.artists.length,
      rowsOf(lists.artists, toggles.name("artists")),
    ),
    columnOf(
      "styles",
      lists.styles.length,
      rowsOf(lists.styles, toggles.name("styles")),
    ),
    titleColumn,
    columnOf(
      "collections",
      favoriteRows.length + collections.length,
      [...favoriteRows, ...rowsOf(collections, toggles.collection)].slice(
        0,
        MATCH_LIMIT,
      ),
    ),
    columnOf(
      "folders",
      lists.folders.length,
      rowsOf(
        folderOptions(lists.folders, filters.selectedFolders, false),
        toggles.folder,
      ),
    ),
    columnOf(
      "years",
      lists.years.length,
      rowsOf(lists.years, toggles.name("years")),
    ),
    columnOf(
      "tags",
      lists.tags.length,
      rowsOf(lists.tags, toggles.name("tags")),
    ),
  ];
  return columns.filter(({ total = 0, error }) => total > 0 || error);
}
