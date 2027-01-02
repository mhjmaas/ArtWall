import { useMemo } from "react";
import {
  collectionOptions,
  favoritesOption,
  foundFolders,
  nameOptions,
  valueOptions,
  type NamedChoice,
  type Option,
} from "@/features/filters/lib/drawerOptions";
import { useMessages } from "@/hooks/useMessages";
import type { CollectionOption, NameLanguages } from "@/lib/api";
import type { Kind } from "@/lib/completeArtwork";
import {
  KIND_FILTERS,
  STATUS_FILTERS,
  type StatusFilter,
} from "@/lib/curation";
import { periodName } from "@/lib/labels";
import { sharedMessages } from "@/lib/language/messages";
import { inOrder, type SortOrder } from "@/lib/sortOrder";
import { folderName } from "@/lib/folderPaths";
import type {
  CollectionChoice,
  FilterOptions,
  FolderChoice,
  OptionalEntryOption,
} from "@/lib/filterOptions";
import { hasWord, searchable, searchWords, wordFinder } from "@/lib/searchText";
import type { FilterState } from "@/lib/wallState";

/** What every tab of the drawer lists: the options that have the words. */
export interface OptionLists {
  /** Null when the words do not find it. */
  favorites: Option<null> | null;
  collections: Option<CollectionOption>[];
  folders: FolderChoice[];
  artists: Option<string>[];
  styles: Option<string>[];
  years: Option<string>[];
  tags: Option<string>[];
  /** All of them, whatever the words. */
  kinds: Option<Kind>[];
  statuses: Option<StatusFilter>[];
}

/** Name the works without an artist or a style as the screen does, to look through. */
function named(
  choices: OptionalEntryOption[],
  without = "",
  languages: NameLanguages = {},
): NamedChoice[] {
  return choices.map(({ value, name, count, also_called, other_name }) => ({
    value,
    name: name ?? without,
    language: name === null ? undefined : languages[name],
    alsoCalled: also_called,
    apart: other_name,
    count,
  }));
}

/** Every name that the words of a search can find, as it is looked through. */
function namesOf(
  lists: (NamedChoice | CollectionChoice)[][],
  folders: FolderChoice[],
  favorites: string,
): string[] {
  const entries = lists.flat().flatMap((one) => {
    const others = "alsoCalled" in one ? one.alsoCalled : undefined;
    const called = "also_called" in one ? one.also_called : others;
    return [one.name, ...Object.values(called ?? {})];
  });
  const inFolders = folders.map(({ folder }) => folderName(folder));
  return [favorites, ...entries, ...inFolders].map(searchable);
}

/** Narrow and order the options. Null until they are loaded. Misspelled are the words
 * that the server found nowhere, or null while it has not answered: then those count
 * that no option has. An option can have one of the server's too, because only the
 * screen has the words for a period. */
export function useOptionLists(
  options: FilterOptions | null,
  filters: FilterState,
  order: SortOrder,
  misspelledInArt: readonly string[] | null,
): OptionLists | null {
  const { labels } = useMessages(sharedMessages);
  // Apart from the rest, because sorting thousands of names again for every key
  // that is pressed takes a while.
  const ordered = useMemo(
    () => {
      if (!options) {
        return null;
      }
      const languages = options.names_in_other_languages;
      return {
        ...options,
        collections: inOrder(options.collections, order),
        artists: inOrder(named(options.artists, labels.none.artist), order),
        styles: inOrder(
          named(options.styles, labels.none.style, languages),
          order,
        ),
        years: options.years.map(({ name, count }) => ({
          value: name,
          name: periodName(name, labels),
          count,
        })),
        tags: inOrder(named(options.tags, undefined, languages), order),
      };
    },
    [options, order, labels],
  );
  const names = useMemo(
    () =>
      ordered &&
      namesOf(
        [
          ordered.collections,
          ordered.artists,
          ordered.styles,
          ordered.years,
          ordered.tags,
        ],
        ordered.folders,
        labels.favorites,
      ),
    [ordered, labels],
  );
  const misspelled = useMemo(
    () =>
      new Set(
        searchWords(filters.query).filter(
          (word) =>
            (misspelledInArt?.includes(word) ?? true) &&
            !names?.some((name) => hasWord(name, word)),
        ),
      ),
    [filters.query, misspelledInArt, names],
  );
  return useMemo(
    () =>
      ordered && {
        favorites: wordFinder(filters.query, misspelled)(labels.favorites)
          ? favoritesOption(ordered.favorites, filters, labels)
          : null,
        collections: collectionOptions(
          ordered.collections,
          ordered.names_in_other_languages,
          filters,
          misspelled,
        ),
        folders: foundFolders(ordered.folders, filters.query, misspelled),
        artists: nameOptions("artists", ordered.artists, filters, misspelled),
        styles: nameOptions("styles", ordered.styles, filters, misspelled),
        years: nameOptions("years", ordered.years, filters, misspelled),
        tags: nameOptions("tags", ordered.tags, filters, misspelled),
        kinds: valueOptions(
          "kind",
          KIND_FILTERS,
          labels.kinds,
          ordered.kinds,
          filters.selectedKinds,
        ),
        statuses: valueOptions(
          "status",
          STATUS_FILTERS,
          labels.statuses,
          ordered.statuses,
          filters.selectedStatuses,
        ),
      },
    [ordered, filters, misspelled, labels],
  );
}
