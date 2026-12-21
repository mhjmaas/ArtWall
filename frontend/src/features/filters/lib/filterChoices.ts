/** Turn filters on and off, and name the ones that are on. */

import type { CollectionOption } from "@/lib/api";
import type { Kind } from "@/lib/completeArtwork";
import { kindName, statusName, type CurationStatus } from "@/lib/curation";
import { nameKey } from "@/lib/searchText";
import { folderName, pathLabel } from "@/lib/wallSections";
import { sameCollection, type FilterState } from "@/lib/wallState";

export type FilterKind =
  | "collections"
  | "folders"
  | "artists"
  | "styles"
  | "years"
  | "tags"
  | "status";

/** The kinds whose options are only names, which differ by more than letter case. */
const NAMED = {
  artists: "selectedArtists",
  styles: "selectedStyles",
  years: "selectedYears",
  tags: "selectedTags",
} as const;
export type NamedKind = keyof typeof NAMED;
const NAMED_KINDS: NamedKind[] = ["artists", "styles", "years", "tags"];

export function selectedNames(filters: FilterState, kind: NamedKind): string[] {
  return filters[NAMED[kind]];
}

export function nameId(kind: NamedKind, name: string): string {
  return `${kind}:${nameKey(name)}`;
}

export function toggleName(
  filters: FilterState,
  kind: NamedKind,
  name: string,
): FilterState {
  const selected = selectedNames(filters, kind);
  const key = nameKey(name);
  const others = selected.filter((other) => nameKey(other) !== key);
  return {
    ...filters,
    [NAMED[kind]]:
      others.length < selected.length ? others : [...selected, name],
  };
}

/** Kinds and statuses are each one of a few values, which a name stands for. */
export function toggleKind(filters: FilterState, kind: Kind): FilterState {
  return { ...filters, selectedKinds: toggled(filters.selectedKinds, kind) };
}

export function toggleStatus(
  filters: FilterState,
  status: CurationStatus,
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
        : [...selectedCollections, { source: collection.source, name: collection.name }],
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
export function activeFilterList(filters: FilterState): ActiveFilter[] {
  const collections = filters.selectedCollections.map((collection) => ({
    kind: "collections" as const,
    id: `${collection.source}:${collection.name}`,
    name: collection.name,
    fullName:
      collection.source === "saved-search"
        ? `${collection.name}, saved search`
        : collection.name,
    without: toggleCollection(filters, collection),
  }));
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
          name: "Favorites",
          fullName: "Favorites",
          without: toggleFavorites(filters),
        },
      ]
    : [];
  const named = NAMED_KINDS.flatMap((kind) =>
    selectedNames(filters, kind).map((name) => ({
      kind,
      id: nameId(kind, name),
      name,
      fullName: name,
      without: toggleName(filters, kind, name),
    })),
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
    valueFilter(`kind:${kind}`, kindName(kind), toggleKind(filters, kind)),
  );
  const statuses = filters.selectedStatuses.map((status) =>
    valueFilter(
      `status:${status}`,
      statusName(status),
      toggleStatus(filters, status),
    ),
  );
  return [
    ...favorites,
    ...collections,
    ...folders,
    ...named,
    ...kinds,
    ...statuses,
  ];
}
