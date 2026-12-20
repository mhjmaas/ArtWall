import { useMemo } from "react";
import {
  collectionOptions,
  favoritesOption,
  foundFolders,
  nameOptions,
  type Option,
} from "@/features/filters/lib/drawerOptions";
import { inOrder, type SortOrder } from "@/lib/sortOrder";
import type {
  CollectionChoice,
  FilterOptions,
  FolderChoice,
} from "@/lib/filterOptions";
import { wordFinder } from "@/lib/searchText";
import type { FilterState } from "@/lib/wallState";

/** What every tab of the drawer lists: the options that have the words. */
export interface OptionLists {
  /** Null when the words do not find it. */
  favorites: Option<null> | null;
  collections: Option<CollectionChoice>[];
  folders: FolderChoice[];
  artists: Option<string>[];
  years: Option<string>[];
  tags: Option<string>[];
}

/** Narrow and order the options. Null until they are loaded. */
export function useOptionLists(
  options: FilterOptions | null,
  filters: FilterState,
  order: SortOrder,
): OptionLists | null {
  // Apart from the rest, because sorting thousands of names again for every key
  // that is pressed takes a while.
  const ordered = useMemo(
    () =>
      options && {
        ...options,
        collections: inOrder(options.collections, order),
        artists: inOrder(options.artists, order),
        tags: inOrder(options.tags, order),
      },
    [options, order],
  );
  return useMemo(
    () =>
      ordered && {
        favorites: wordFinder(filters.query)("Favorites")
          ? favoritesOption(ordered.favorites, filters)
          : null,
        collections: collectionOptions(ordered.collections, filters),
        folders: foundFolders(ordered.folders, filters.query),
        artists: nameOptions("artists", ordered.artists, filters),
        years: nameOptions("years", ordered.years, filters),
        tags: nameOptions("tags", ordered.tags, filters),
      },
    [ordered, filters],
  );
}
