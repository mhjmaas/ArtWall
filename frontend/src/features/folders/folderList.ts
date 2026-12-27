/** The rows of the folder list. */

import { folderName, parentOf } from "@/lib/wallSections";
import type { Folder } from "./api";

/** A folder as the list shows it. */
export interface FolderRow {
  folder: Folder;
  name: string;
  /** How many folders it is inside, the art root's own ones being 1. */
  depth: number;
  hasFolders: boolean;
}

/**
 * The art root and its own folders, and the folders in those that are open. The
 * folders come in the order of the wall, so each one's folders follow it.
 */
export function visibleRows(
  folders: Folder[],
  /** What the art root is called. */
  artRoot: string,
  open: ReadonlySet<string>,
): FolderRow[] {
  const parents = new Set(
    folders.filter(({ path }) => path).map(({ path }) => parentOf(path)),
  );
  const shown = (path: string): boolean =>
    path === "" ||
    parentOf(path) === "" ||
    (open.has(parentOf(path)) && shown(parentOf(path)));
  return folders
    .filter(({ path }) => shown(path))
    .map((folder) => {
      const { path } = folder;
      return {
        folder,
        name: path ? folderName(path) : artRoot,
        depth: path ? path.split("/").length : 0,
        hasFolders: path !== "" && parents.has(path),
      };
    });
}
