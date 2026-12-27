/** What Artwall knows of a picture that it had before. */

import { isRecord } from "@/lib/guards";
import {
  isCompleteArtwork,
  isKind,
  type CompleteArtwork,
  type Kind,
} from "@/lib/completeArtwork";
import { folderName } from "@/lib/wallSections";

/** Where a missing work was. */
interface EarlierFolder {
  folder: string;
  is_there: boolean;
  /** What all the folders that it was in are marked as, and which folder has the mark:
   * the folder itself, or the nearest one around it. */
  marks: { folder: string; kind: Kind; marked: string }[];
}

/** The work that is the very same file. */
export interface KnownPicture {
  artwork: CompleteArtwork;
  /** Null while it hangs. */
  was_in: EarlierFolder | null;
}

/** A missing work, which comes back with its file. */
export interface ReturningWork extends KnownPicture {
  was_in: EarlierFolder;
}

function isEarlierFolder(value: unknown): value is EarlierFolder {
  return (
    isRecord(value) &&
    typeof value.folder === "string" &&
    typeof value.is_there === "boolean" &&
    Array.isArray(value.marks) &&
    value.marks.every(
      (mark: unknown) =>
        isRecord(mark) &&
        typeof mark.folder === "string" &&
        typeof mark.marked === "string" &&
        isKind(mark.kind),
    )
  );
}

export function isKnownPicture(value: unknown): value is KnownPicture {
  return (
    isRecord(value) &&
    isCompleteArtwork(value.artwork) &&
    (value.was_in === null || isEarlierFolder(value.was_in))
  );
}

/** Whether the work is on the wall. */
export const hangs = (known: KnownPicture | null): known is KnownPicture =>
  known !== null && known.was_in === null;

/** The work that comes back when the picture is added. A crop is a work of its own. */
export function returningWork(
  known: KnownPicture | null,
  isCropped: boolean,
): ReturningWork | null {
  return known?.was_in && !isCropped
    ? { ...known, was_in: known.was_in }
    : null;
}

/** Of the marks of its folders, the strongest gives a work its kind, as in moves.py. */
const STRENGTH: Record<Kind, number> = { art: 1, other: 2, "ai-image": 3 };

/** The kind that a work keeps from an earlier folder, whatever the new one is marked as.
 * Null when that one decides. */
export function earlierKind(
  { was_in: { marks } }: ReturningWork,
  /** The folder that it goes to. */
  folder: { path: string; kind: Kind | null },
  /** What the user said that this one holds, which counts for its missing files too. */
  holds: Kind | null,
): Kind | null {
  const inside = `${folder.path}/`;
  // A folder inside it that has a mark of its own keeps that.
  const follows = (from: string, marked: string) =>
    (from === folder.path || from.startsWith(inside)) &&
    !marked.startsWith(inside);
  let strongest: Kind | null = null;
  for (const { folder: from, kind, marked } of marks) {
    const now = holds && follows(from, marked) ? holds : kind;
    if (!strongest || STRENGTH[now] > STRENGTH[strongest]) {
      strongest = now;
    }
  }
  const here = holds ?? folder.kind;
  return strongest &&
    strongest !== "art" &&
    (!here || STRENGTH[strongest] > STRENGTH[here])
    ? strongest
    : null;
}

/** What the page says of the picture. Null when there is nothing to say of a crop. */
export function knownWords(
  known: KnownPicture,
  isCropped: boolean,
): { title: string; text: string } | null {
  const { was_in: wasIn } = known;
  if (!wasIn) {
    return {
      title: "This picture is on your wall already",
      text: isCropped
        ? "The crop hangs beside it, as a work of its own."
        : "Artwall does not add it twice. You can add a crop of it.",
    };
  }
  if (isCropped) {
    return null;
  }
  const back =
    "It was missing. Adding it brings the work back, with everything known about it.";
  return {
    title: "Artwall knows this picture",
    text: wasIn.is_there
      ? back
      : `${back} Its folder, “${folderName(wasIn.folder)}”, is not there now.`,
  };
}
