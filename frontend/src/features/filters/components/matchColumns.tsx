/** What the words find of every kind, as columns of the Matches tab. */

import CoverPicture from "./CoverPicture";
import {
  folderOptions,
  type Option,
} from "@/features/filters/lib/drawerOptions";
import { inOrder } from "@/lib/sortOrder";
import type { FilterKind, NamedKind } from "@/features/filters/lib/filterChoices";
import type { CollectionChoice } from "@/lib/filterOptions";
import { MATCH_LIMIT, type MatchColumn } from "./MatchList";
import OptionRow from "./OptionRow";
import { detailPath, isPlainLeftClick } from "@/lib/navigation/routing";
import type { OptionLists } from "@/features/filters/hooks/useOptionLists";
import type { TitleMatches } from "@/features/filters/hooks/useTitleMatches";
import type { FilterState } from "@/lib/wallState";

interface Matches {
  lists: OptionLists;
  titles: TitleMatches;
  filters: FilterState;
  toggles: {
    favorites: () => void;
    collection: (collection: CollectionChoice) => void;
    folder: (folder: string) => void;
    name: (kind: NamedKind) => (name: string) => void;
  };
  onShowAll: (kind: FilterKind) => void;
  onOpenDetail: (artworkId: string) => void;
}

/** The options of one kind, the largest first. */
function rowsOf<T>(
  options: Option<T>[],
  onToggle: (value: T) => void,
): MatchColumn["rows"] {
  return inOrder(options, "count")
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
  toggles,
  onShowAll,
  onOpenDetail,
}: Matches): MatchColumn[] {
  const { favorites, collections } = lists;
  const favoriteRows = favorites ? rowsOf([favorites], toggles.favorites) : [];
  const titleColumn: MatchColumn = {
    title: "Titles",
    total: titles.total,
    wide: true,
    error: titles.error && (
      <p role="alert" className="drawer-note">
        The titles could not be loaded. {titles.error}{" "}
        <button type="button" className="text-link" onClick={titles.reload}>
          Try again
        </button>
      </p>
    ),
    rows: titles.items.map((artwork) => ({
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
            <span className="line-clamp-2">{artwork.title}</span>
          </span>
        </a>
      ),
    })),
  };
  const columns: MatchColumn[] = [
    {
      title: "Artists",
      total: lists.artists.length,
      rows: rowsOf(lists.artists, toggles.name("artists")),
      onShowAll: () => onShowAll("artists"),
    },
    {
      title: "Styles",
      total: lists.styles.length,
      rows: rowsOf(lists.styles, toggles.name("styles")),
      onShowAll: () => onShowAll("styles"),
    },
    titleColumn,
    {
      title: "Collections",
      total: favoriteRows.length + collections.length,
      rows: [...favoriteRows, ...rowsOf(collections, toggles.collection)].slice(
        0,
        MATCH_LIMIT,
      ),
      onShowAll: () => onShowAll("collections"),
    },
    {
      title: "Folders",
      total: lists.folders.length,
      rows: rowsOf(
        folderOptions(lists.folders, filters.selectedFolders, false),
        toggles.folder,
      ),
      onShowAll: () => onShowAll("folders"),
    },
    {
      title: "Years",
      total: lists.years.length,
      rows: rowsOf(lists.years, toggles.name("years")),
      onShowAll: () => onShowAll("years"),
    },
    {
      title: "Tags",
      total: lists.tags.length,
      rows: rowsOf(lists.tags, toggles.name("tags")),
      onShowAll: () => onShowAll("tags"),
    },
  ];
  return columns.filter(({ total = 0, error }) => total > 0 || error);
}
