/** The folders of the art root, and what each one holds. */

import { requestValidated } from "@/lib/api";
import { isCount, isRecord } from "@/lib/guards";
import { isKind, KINDS, type Kind } from "@/lib/completeArtwork";

const ADDRESS = "/api/folders";

/** A folder with artwork in it or below it. The art root's path is empty. */
export interface Folder {
  path: string;
  /** Its pictures and those in its subfolders. */
  count: number;
  /** Of those, the ones that a user gave a kind of their own. */
  own: number;
  /** And the ones that are of another kind because they are also in another folder. */
  by_other_folder: number;
  /** Null: it follows the folder around it. */
  mark: Kind | null;
  /** Its mark, or else the one around it. */
  kind: Kind;
}

export type KindCounts = Record<Kind, number>;

/** Every folder in the order of the wall, and the artworks by kind. */
export interface Folders {
  /** Where the art root is on the server. */
  root: string;
  folders: Folder[];
  summary: KindCounts;
}

function isFolder(value: unknown): value is Folder {
  return (
    isRecord(value) &&
    typeof value.path === "string" &&
    isCount(value.count) &&
    isCount(value.own) &&
    isCount(value.by_other_folder) &&
    (value.mark === null || isKind(value.mark)) &&
    isKind(value.kind)
  );
}

function isKindCounts(value: unknown): value is KindCounts {
  return isRecord(value) && KINDS.every((kind) => isCount(value[kind]));
}

function isFolders(value: unknown): value is Folders {
  return (
    isRecord(value) &&
    typeof value.root === "string" &&
    Array.isArray(value.folders) &&
    value.folders.every(isFolder) &&
    isKindCounts(value.summary)
  );
}

export function requestFolders(signal: AbortSignal): Promise<Folders> {
  return requestValidated(ADDRESS, { signal }, isFolders);
}

/** Mark what a folder holds, or let it follow the one around it with null. */
export function markFolder(
  folder: string,
  kind: Kind | null,
): Promise<Folders> {
  return requestValidated(
    `${ADDRESS}/mark`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder, kind }),
    },
    isFolders,
  );
}
