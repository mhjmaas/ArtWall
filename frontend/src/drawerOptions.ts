/** The lists of options in the filter drawer, narrowed and in order. */

import type {
  CollectionChoice,
  Cover,
  FilterOptions,
  FolderChoice,
  NameChoice,
} from "./filterOptions";
import {
  isInside,
  nameId,
  selectedNames,
  type NamedKind,
} from "./filterChoices";
import { wordFinder } from "./searchText";
import { folderName, parentOf, pathLabel } from "./wallSections";
import { sameCollection, type FilterState } from "./wallState";

/**
 * Whether an option is on. "partly" means that something inside it is, and
 * "included" that something around it is, which leaves nothing to choose.
 */
export type OptionMark = "on" | "off" | "partly" | "included";

export interface Option<T> {
  id: string;
  name: string;
  /** What tells it apart from others with its name, such as its path. */
  detail?: string;
  count: number;
  mark: OptionMark;
  /** Left out by lists without pictures. */
  cover?: Cover | null;
  icon?: "favorite" | "saved-search";
  /** Whether it has options inside it to go on to. */
  opens?: boolean;
  value: T;
}

export type SortOrder = "count" | "name";

const byName = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

/** Put choices in order, the same ones in the same order every time. */
export function inOrder<T extends { name: string; count: number }>(
  choices: T[],
  order: SortOrder,
): T[] {
  return [...choices].sort(
    (a, b) =>
      (order === "count" ? b.count - a.count : 0) ||
      byName.compare(a.name, b.name),
  );
}

export function favoritesOption(
  favorites: FilterOptions["favorites"],
  { favoritesOnly }: FilterState,
): Option<null> {
  return {
    id: "favorites",
    name: "Favorites",
    ...favorites,
    mark: favoritesOnly ? "on" : "off",
    icon: "favorite",
    value: null,
  };
}

export function collectionOptions(
  collections: CollectionChoice[],
  { query, selectedCollections }: FilterState,
): Option<CollectionChoice>[] {
  const hasWords = wordFinder(query);
  return collections
    .filter(({ name }) => hasWords(name))
    .map((collection) => ({
      id: `${collection.source}:${collection.name}`,
      name: collection.name,
      count: collection.count,
      mark: selectedCollections.some((selected) =>
        sameCollection(selected, collection),
      )
        ? "on"
        : "off",
      cover: collection.cover,
      icon: collection.source === "saved-search" ? "saved-search" : undefined,
      value: collection,
    }));
}

/** The options of a kind that only has names. */
export function nameOptions(
  kind: NamedKind,
  choices: NameChoice[],
  filters: FilterState,
): Option<string>[] {
  const hasWords = wordFinder(filters.query);
  const selected = new Set(
    selectedNames(filters, kind).map((name) => nameId(kind, name)),
  );
  return choices
    .filter(({ name }) => hasWords(name))
    .map(({ name, count }) => {
      const id = nameId(kind, name);
      return {
        id,
        name,
        count,
        mark: selected.has(id) ? "on" : "off",
        value: name,
      };
    });
}

/** How a folder stands to the selected ones. */
export function folderMark(folder: string, selected: string[]): OptionMark {
  if (selected.includes(folder)) {
    return "on";
  }
  if (selected.some((other) => isInside(folder, other))) {
    return "included";
  }
  return selected.some((other) => isInside(other, folder)) ? "partly" : "off";
}

/** Folders whose own name has the words, from anywhere in the tree. */
export function foundFolders(
  folders: FolderChoice[],
  query: string,
): FolderChoice[] {
  const hasWords = wordFinder(query);
  return folders.filter(({ folder }) => hasWords(folderName(folder)));
}

export function folderOptions(
  folders: FolderChoice[],
  selected: string[],
  showPath: boolean,
  opens?: (folder: string) => boolean,
): Option<string>[] {
  return folders.map(({ folder, count }) => ({
    id: `folder:${folder}`,
    name: folderName(folder),
    detail: showPath ? pathLabel(parentOf(folder)) : undefined,
    count,
    mark: folderMark(folder, selected),
    opens: opens?.(folder),
    value: folder,
  }));
}

/** Folders by the folder that they are in. An empty name is the art root. */
export function foldersByParent(
  folders: FolderChoice[],
): ReadonlyMap<string, FolderChoice[]> {
  const children = new Map<string, FolderChoice[]>();
  for (const choice of folders) {
    const parent = parentOf(choice.folder);
    const siblings = children.get(parent);
    if (siblings) {
      siblings.push(choice);
    } else {
      children.set(parent, [choice]);
    }
  }
  return children;
}
