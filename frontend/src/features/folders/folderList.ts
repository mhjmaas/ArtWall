/** The rows of the folder list, and what they say. */

import type { Kind } from "@/lib/completeArtwork";
import { folderName, parentOf } from "@/lib/wallSections";
import { counted } from "@/lib/wallState";
import type { Folder, KindCounts } from "./api";

/** The choices of what a folder holds, in the words of the list. */
export const MARKS: { kind: Kind; name: string }[] = [
  { kind: "art", name: "Art" },
  { kind: "ai-image", name: "AI images" },
  { kind: "other", name: "Other" },
];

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
  root: string,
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
        name: path ? folderName(path) : `All of ${root}`,
        depth: path ? path.split("/").length : 0,
        hasFolders: path !== "" && parents.has(path),
      };
    });
}

/** How many pictures a folder has, and how many of them are of another kind: by the
 * user's choice, or because of a copy in another folder. */
export function countText(folder: Folder): string {
  const { count, own, by_other_folder: byOthers } = folder;
  return [
    count.toLocaleString("en"),
    own && `${own.toLocaleString("en")} set by you`,
    byOthers && `${byOthers.toLocaleString("en")} set by another folder`,
  ]
    .filter(Boolean)
    .join(", ");
}

/** How many works are art, and that the rest is never sent to a model. */
export function summaryText(summary: KindCounts): string {
  const art = `${counted(summary.art, "work", "works")} of art for the Curator.`;
  const rest = [
    summary["ai-image"] &&
      counted(summary["ai-image"], "AI image", "AI images"),
    summary.other && counted(summary.other, "other picture", "other pictures"),
  ].filter(Boolean);
  if (rest.length === 0) {
    return art;
  }
  const one = summary["ai-image"] + summary.other === 1;
  return `${art} ${rest.join(" and ")} ${one ? "is" : "are"} never sent to a model.`;
}
