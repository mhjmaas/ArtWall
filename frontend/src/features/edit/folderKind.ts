/** What the field Kind shows while nobody chose a kind for the picture itself. */

import { KINDS, type Kind } from "@/lib/completeArtwork";

export interface FolderKind {
  /** Null while no folder tells it. */
  kind: Kind | null;
  /** Who tells it, as the field names where a value came from. */
  from: string;
}

export const asItsFolder = (kind: Kind | null): FolderKind => ({
  kind,
  from: "Its folder",
});

/** An earlier folder says more than the one that a picture goes to. */
export const asBefore = (kind: Kind): FolderKind => ({
  kind,
  from: "Its earlier folder",
});

/** The kind of one picture, and not of many as the filters name it. */
const kindName = (kind: Kind) =>
  KINDS.find(({ id }) => id === kind)?.name ?? kind;

/** Say in words which kind it is. */
export function kindText(own: Kind | null, folder: FolderKind | null): string {
  if (own) {
    return kindName(own);
  }
  return folder?.kind
    ? `${kindName(folder.kind)}, as its folder`
    : "As its folder";
}
