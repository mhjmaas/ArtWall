/** The lists of options in the filter drawer, narrowed and in order. */

import type { CollectionOption, NameLanguages } from "@/lib/api";
import type {
  CollectionChoice,
  Cover,
  FilterOptions,
  FolderChoice,
  ValueChoice,
} from "@/lib/filterOptions";
import {
  collectionId,
  isInside,
  nameId,
  selectedNames,
  type NamedKind,
} from "./filterChoices";
import type { Labels } from "@/lib/labels";
import {
  nameFinder,
  onScreenFirst,
  type AlsoCalled,
  type NameMatch,
  type OtherName,
} from "@/lib/nameMatches";
import { collectionsIn } from "@/lib/navigation/filterParameters";
import { wordFinder, type Misspelled } from "@/lib/searchText";
import { folderName, parentOf, pathLabel } from "@/lib/folderPaths";
import { sameCollection, type FilterState } from "@/lib/wallState";

/**
 * Whether an option is on. "partly" means that something inside it is, and
 * "included" that something around it is, which leaves nothing to choose.
 */
export type OptionMark = "on" | "off" | "partly" | "included";

export interface Option<T> extends NameMatch {
  id: string;
  name: string;
  /** That of the name, when it is not the one of Artwall. */
  language?: string;
  /** What tells it apart from others with its name, such as its path. */
  detail?: string;
  /** The same for an entry: its name in another language. One that has the words of the
   * search shows in its place. */
  apart?: OtherName | null;
  count: number;
  mark: OptionMark;
  /** Left out by lists without pictures. */
  cover?: Cover | null;
  icon?: "favorite" | "saved-search";
  /** Whether it has options inside it to go on to. */
  opens?: boolean;
  value: T;
}

export function favoritesOption(
  favorites: FilterOptions["favorites"],
  { favoritesOnly }: FilterState,
  labels: Labels,
): Option<null> {
  return {
    id: "favorites",
    name: labels.favorites,
    ...favorites,
    mark: favoritesOnly ? "on" : "off",
    icon: "favorite",
    value: null,
  };
}

export function collectionOptions(
  collections: CollectionChoice[],
  languages: NameLanguages,
  { query, selectedCollections }: FilterState,
  misspelled: Misspelled,
): Option<CollectionOption>[] {
  const find = nameFinder(query, misspelled);
  const options = collections.flatMap(
    (collection): Option<CollectionOption>[] => {
      const [filter] = collectionsIn([collection.value]);
      const match = find(collection.name, collection.also_called);
      return match && filter
        ? [
            {
              ...match,
              id: collectionId(filter),
              name: collection.name,
              // A saved search has the name that a user gave it, in any language.
              language:
                collection.source === "sidecar"
                  ? languages[collection.name]
                  : undefined,
              count: collection.count,
              mark: selectedCollections.some((selected) =>
                sameCollection(selected, filter),
              )
                ? "on"
                : "off",
              cover: collection.cover,
              icon:
                collection.source === "saved-search"
                  ? "saved-search"
                  : undefined,
              apart: collection.other_name,
              value: filter,
            },
          ]
        : [];
    },
  );
  return onScreenFirst(options);
}

/** An option of a kind that only has names, with what it is called on the screen. */
export interface NamedChoice {
  /** What filters by it. */
  value: string;
  name: string;
  language?: string;
  alsoCalled?: AlsoCalled;
  apart?: OtherName | null;
  count: number;
}

/** The options of a kind that only has names. */
export function nameOptions(
  kind: NamedKind,
  choices: NamedChoice[],
  filters: FilterState,
  misspelled: Misspelled,
): Option<string>[] {
  const find = nameFinder(filters.query, misspelled);
  const selected = new Set(
    selectedNames(filters, kind).map((value) => nameId(kind, value)),
  );
  const options = choices.flatMap(
    ({ value, name, language, alsoCalled, apart, count }): Option<string>[] => {
      const match = find(name, alsoCalled);
      const id = nameId(kind, value);
      const mark = selected.has(id) ? "on" : "off";
      return match
        ? [{ ...match, id, name, language, apart, count, mark, value }]
        : [];
    },
  );
  return onScreenFirst(options);
}

/** The options of a kind that has a few fixed values, in their own order. */
export function valueOptions<T extends string>(
  idPrefix: string,
  values: readonly T[],
  names: Record<T, string>,
  choices: ValueChoice<T>[],
  selected: T[],
): Option<T>[] {
  return values.map((id) => ({
    id: `${idPrefix}:${id}`,
    name: names[id],
    count: choices.find((choice) => choice.name === id)?.count ?? 0,
    mark: selected.includes(id) ? "on" : "off",
    value: id,
  }));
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
  misspelled: Misspelled,
): FolderChoice[] {
  const hasWords = wordFinder(query, misspelled);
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
