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
import {
  shownName,
  valueOf,
  type NamedKind,
} from "@/features/filters/lib/filterChoices";
import { useMessages } from "@/hooks/useMessages";
import type { NameLanguages } from "@/lib/api";
import type { Kind } from "@/lib/completeArtwork";
import {
  KIND_FILTERS,
  STATUS_FILTERS,
  type StatusFilter,
} from "@/lib/curation";
import type { Labels } from "@/lib/labels";
import { sharedMessages } from "@/lib/language/messages";
import { inOrder, type SortOrder } from "@/lib/sortOrder";
import type {
  CollectionChoice,
  FilterOptions,
  FolderChoice,
  NameChoice,
  OptionalEntryOption,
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
  styles: Option<string>[];
  years: Option<string>[];
  tags: Option<string>[];
  /** All of them, whatever the words. */
  kinds: Option<Kind>[];
  statuses: Option<StatusFilter>[];
}

/** Give names the words that the screen has for them, to look through. */
function named(
  kind: NamedKind,
  choices: (NameChoice | OptionalEntryOption)[],
  labels: Labels,
  languages: NameLanguages = {},
): NamedChoice[] {
  return choices.map((choice) => {
    const { name, count } = choice;
    const value = valueOf(kind, name);
    return {
      value,
      name: shownName(kind, value, labels),
      language: name === null ? undefined : languages[name],
      alsoCalled: "also_called" in choice ? choice.also_called : undefined,
      count,
    };
  });
}

/** Narrow and order the options. Null until they are loaded. */
export function useOptionLists(
  options: FilterOptions | null,
  filters: FilterState,
  order: SortOrder,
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
        artists: inOrder(named("artists", options.artists, labels), order),
        styles: inOrder(
          named("styles", options.styles, labels, languages),
          order,
        ),
        years: named("years", options.years, labels),
        tags: inOrder(named("tags", options.tags, labels, languages), order),
      };
    },
    [options, order, labels],
  );
  return useMemo(
    () =>
      ordered && {
        favorites: wordFinder(filters.query)(labels.favorites)
          ? favoritesOption(ordered.favorites, filters, labels)
          : null,
        collections: collectionOptions(
          ordered.collections,
          ordered.names_in_other_languages,
          filters,
        ),
        folders: foundFolders(ordered.folders, filters.query),
        artists: nameOptions("artists", ordered.artists, filters),
        styles: nameOptions("styles", ordered.styles, filters),
        years: nameOptions("years", ordered.years, filters),
        tags: nameOptions("tags", ordered.tags, filters),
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
    [ordered, filters, labels],
  );
}
