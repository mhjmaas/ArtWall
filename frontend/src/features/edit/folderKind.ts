/** What the field Kind says while nobody chose a kind for the picture itself. */

import { KINDS, type Kind } from "@/lib/completeArtwork";

export interface FolderKind {
  text: string;
  /** The kind goes by the folder alone, so the field shows it without a choice. One that
   * the user chose before stays in the form, for when the folder no longer decides. */
  decides: boolean;
}

/** Nobody chose a folder yet. */
export const AS_ITS_FOLDER: FolderKind = {
  text: "As its folder",
  decides: false,
};
/** Nobody marked the folder, so there is nothing to follow. */
export const CHOOSE_ONE: FolderKind = { text: "Choose one", decides: false };

/** The kind of one picture, and not of many as the filters name it. */
const kindName = (kind: Kind) =>
  KINDS.find(({ id }) => id === kind)?.name ?? kind;

export function asItsFolder(kind: Kind, decides = false): FolderKind {
  return { text: `${kindName(kind)}, as its folder`, decides };
}

/** An earlier folder says more than the one that a picture goes to. */
export const asBefore = (kind: Kind): FolderKind => ({
  text: kindName(kind),
  decides: false,
});

/** Say which kind it is, as the field shows it. */
export function kindText(own: Kind | null, folder: FolderKind): string {
  return own ? kindName(own) : folder.text;
}
