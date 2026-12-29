/** Turn filters on and off, and name the ones that are on. */

import type { CollectionOption } from "@/lib/api";
import type { Kind } from "@/lib/completeArtwork";
import type { StatusFilter } from "@/lib/curation";
import { collectionName, filterName, periodName, type Labels } from "@/lib/labels";
import {
  filterKey,
  nameInFilter,
  type FilterCalls,
  type NameField,
} from "@/lib/nameFilters";
import { nameKey } from "@/lib/searchText";
import { folderName, pathLabel } from "@/lib/folderPaths";
import { sameCollection, type FilterState } from "@/lib/wallState";

export type FilterKind =
  | "collections"
  | "folders"
  | "artists"
  | "styles"
  | "years"
  | "tags"
  | "status";

/** The kinds that have a list of options, and not a few that are always the same. */
export type ListedKind = Exclude<FilterKind, "status">;

/** The kinds whose options are only names, which differ by more than letter case. */
const NAMED = {
  artists: "selectedArtists",
  styles: "selectedStyles",
  years: "selectedYears",
  tags: "selectedTags",
} as const;
export type NamedKind = keyof typeof NAMED;
const NAMED_KINDS: NamedKind[] = ["artists", "styles", "years", "tags"];

/** The kinds that also find works without a name. The names of the others are what
 * filters by them. */
const FIELDS: Partial<Record<NamedKind, NameField>> = {
  artists: "artist",
  styles: "style",
};

export function selectedNames(filters: FilterState, kind: NamedKind): string[] {
  return filters[NAMED[kind]];
}

/** Tell the values of a kind apart. Works without a name have none in it. */
export function nameId(kind: NamedKind, value: string): string {
  const field = FIELDS[kind];
  const key = field ? filterKey(field, value) : nameKey(value);
  return `${kind}:${key ?? ""}`;
}

/** What the screen calls a value of a kind. */
function shownName(
  kind: NamedKind,
  value: string,
  labels: Labels,
  called: FilterCalls,
): string {
  const field = FIELDS[kind];
  if (field) {
    return filterName(field, value, labels, called);
  }
  return kind === "years"
    ? periodName(value, labels)
    : nameInFilter(called, "tag", value);
}

export function toggleName(
  filters: FilterState,
  kind: NamedKind,
  value: string,
): FilterState {
  const selected = selectedNames(filters, kind);
  const id = nameId(kind, value);
  const others = selected.filter((other) => nameId(kind, other) !== id);
  return {
    ...filters,
    [NAMED[kind]]:
      others.length < selected.length ? others : [...selected, value],
  };
}

/** Kinds and statuses are each one of a few values, which a name stands for. */
export function toggleKind(filters: FilterState, kind: Kind): FilterState {
  return { ...filters, selectedKinds: toggled(filters.selectedKinds, kind) };
}

export function toggleStatus(
  filters: FilterState,
  status: StatusFilter,
): FilterState {
  return {
    ...filters,
    selectedStatuses: toggled(filters.selectedStatuses, status),
  };
}

function toggled<T>(selected: T[], value: T): T[] {
  return selected.includes(value)
    ? selected.filter((other) => other !== value)
    : [...selected, value];
}

export function toggleFavorites(filters: FilterState): FilterState {
  return { ...filters, favoritesOnly: !filters.favoritesOnly };
}

/** Whether a folder is somewhere inside another one. */
export function isInside(folder: string, ancestor: string): boolean {
  return folder.startsWith(`${ancestor}/`);
}

/** A folder brings everything inside it, so those folders need no filter then. */
export function toggleFolder(
  filters: FilterState,
  folder: string,
): FilterState {
  const { selectedFolders } = filters;
  return {
    ...filters,
    selectedFolders: selectedFolders.includes(folder)
      ? selectedFolders.filter((selected) => selected !== folder)
      : [
          ...selectedFolders.filter((selected) => !isInside(selected, folder)),
          folder,
        ],
  };
}

/** Tell the collections apart, as addresses do. */
export const collectionId = ({ source, name }: CollectionOption): string =>
  `${source}:${name}`;

export function toggleCollection(
  filters: FilterState,
  collection: CollectionOption,
): FilterState {
  const { selectedCollections } = filters;
  const others = selectedCollections.filter(
    (selected) => !sameCollection(selected, collection),
  );
  return {
    ...filters,
    selectedCollections:
      others.length < selectedCollections.length
        ? others
        : [...selectedCollections, collection],
  };
}

/** A filter that is on. */
export interface ActiveFilter {
  /** The same as that of its option. */
  id: string;
  kind: FilterKind;
  name: string;
  /** The name with what tells it apart, such as a folder's path. */
  fullName: string;
  /** The filters without this one. */
  without: FilterState;
}

/** List every filter that is on. A new kind of filter needs one entry here. */
export function activeFilterList(
  filters: FilterState,
  labels: Labels,
  called: FilterCalls,
): ActiveFilter[] {
  const collections = filters.selectedCollections.map((collection) => {
    const name = collectionName(collection, called);
    return {
      kind: "collections" as const,
      id: collectionId(collection),
      name,
      fullName:
        collection.source === "saved-search" ? labels.savedSearch(name) : name,
      without: toggleCollection(filters, collection),
    };
  });
  const folders = filters.selectedFolders.map((folder) => ({
    kind: "folders" as const,
    id: `folder:${folder}`,
    name: folderName(folder),
    fullName: pathLabel(folder),
    without: toggleFolder(filters, folder),
  }));
  const favorites = filters.favoritesOnly
    ? [
        {
          id: "favorites",
          kind: "collections" as const,
          name: labels.favorites,
          fullName: labels.favorites,
          without: toggleFavorites(filters),
        },
      ]
    : [];
  const named = NAMED_KINDS.flatMap((kind) =>
    selectedNames(filters, kind).map((value) => {
      const name = shownName(kind, value, labels, called);
      return {
        kind,
        id: nameId(kind, value),
        name,
        fullName: name,
        without: toggleName(filters, kind, value),
      };
    }),
  );
  // Both are in the "Kind and status" tab.
  const valueFilter = (id: string, name: string, without: FilterState) => ({
    kind: "status" as const,
    id,
    name,
    fullName: name,
    without,
  });
  const kinds = filters.selectedKinds.map((kind) =>
    valueFilter(`kind:${kind}`, labels.kinds[kind], toggleKind(filters, kind)),
  );
  const statuses = filters.selectedStatuses.map((status) =>
    valueFilter(
      `status:${status}`,
      labels.statuses[status],
      toggleStatus(filters, status),
    ),
  );
  const untranslated = filters.untranslated
    ? [
        {
          ...valueFilter(
            `untranslated:${filters.untranslated}`,
            labels.notTranslated,
            { ...filters, untranslated: null },
          ),
          fullName: labels.untranslated(filters.untranslated),
        },
      ]
    : [];
  return [
    ...favorites,
    ...collections,
    ...folders,
    ...named,
    ...kinds,
    ...statuses,
    ...untranslated,
  ];
}
