/** The rows of the list of folders to choose from, and what they say. */

import type { Kind } from "@/lib/completeArtwork";
import { sharedMessages } from "@/lib/language/messages";
import { wordFinder } from "@/lib/searchText";
import { folderName, parentOf, pathLabel } from "@/lib/folderPaths";
import type { FolderToChoose } from "@/features/adding/savingApi";

export const ART_ROOT = "Your art folder itself";

/** A folder as the button for it says it. */
export const folderLabel = (path: string) =>
  path ? pathLabel(path) : ART_ROOT;

export const markName = (kind: Kind | null) =>
  kind ? sharedMessages.en.labels.kinds[kind] : "No mark";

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
        name: path ? folderName(path) : ART_ROOT,
        note: path ? "" : "Its works hang without a heading",
        depth: foldersAround(path).length,
        hasFolders: path !== "" && parents.has(path),
      };
    });
}
