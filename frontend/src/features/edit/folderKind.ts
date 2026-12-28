/** What the field Kind shows while nobody chose a kind for the picture itself. */

import type { Kind } from "@/lib/completeArtwork";
import type { SharedMessages } from "@/lib/language/messages";
import type { EditWords } from "./messages";

export interface FolderKind {
  /** Null while no folder tells it. */
  kind: Kind | null;
  /** Who tells it. */
  from: "folder" | "earlier-folder";
}

export const asItsFolder = (kind: Kind | null): FolderKind => ({
  kind,
  from: "folder",
});

/** An earlier folder says more than the one that a picture goes to. */
export const asBefore = (kind: Kind): FolderKind => ({
  kind,
  from: "earlier-folder",
});

/** Say in words which kind it is. */
export function kindText(
  own: Kind | null,
  folder: FolderKind | null,
  words: EditWords,
  { markChoice: { picture } }: SharedMessages,
): string {
  if (own) {
    return picture.kinds[own];
  }
  return folder?.kind
    ? picture.follows(picture.kinds[folder.kind])
    : words.asItsFolder;
}
