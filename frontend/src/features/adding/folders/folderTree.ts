/** The rows of the list of folders to choose from, and what they say. */

import { wordFinder } from "@/lib/searchText";
import { folderName, parentOf, pathLabel } from "@/lib/folderPaths";
import type { FolderToChoose } from "@/features/adding/savingApi";
import type { FolderWords } from "./messages";

/** A folder as the button for it says it. */
export const folderLabel = (path: string, { artRoot }: FolderWords) =>
  path ? pathLabel(path) : artRoot;

export interface FolderRow {
  folder: FolderToChoose;
  name: string;
  /** What stands under the name. */
  note: string;
  /** How many folders it is inside, as far as the list shows that. */
  depth: number;
  hasFolders: boolean;
}

/** Every folder around one, without the art root. */
export function foldersAround(path: string): string[] {
  const parent = parentOf(path);
  return parent ? [...foldersAround(parent), parent] : [];
}

/**
 * The art root and its own folders, and the folders in those that are open. The
 * folders come in the order of the wall, so each one's folders follow it. A search
 * looks in all names, and shows under each where it is.
 */
export function folderRows(
  folders: FolderToChoose[],
  open: ReadonlySet<string>,
  query: string,
  words: FolderWords,
): FolderRow[] {
  if (query.trim()) {
    const hasWords = wordFinder(query);
    return folders
      .filter(({ path }) => path && hasWords(folderName(path)))
      .map((folder) => ({
        folder,
        name: folderName(folder.path),
        note: pathLabel(parentOf(folder.path)),
        depth: 0,
        hasFolders: false,
      }));
  }
  const parents = new Set(folders.map(({ path }) => parentOf(path)));
  return folders
    .filter(({ path }) => foldersAround(path).every((one) => open.has(one)))
    .map((folder) => {
      const { path } = folder;
      return {
        folder,
        name: path ? folderName(path) : words.artRoot,
        note: path ? "" : words.artRootNote,
        depth: foldersAround(path).length,
        hasFolders: path !== "" && parents.has(path),
      };
    });
}
