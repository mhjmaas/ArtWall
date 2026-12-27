/** The folders to choose from, the name that a picture gets there, and saving it. */

import { requestValidated } from "@/lib/api";
import { isCount, isNullableString, isRecord } from "@/lib/guards";
import { RequestError } from "@/lib/requestErrors";
import {
  isCompleteArtwork,
  isKind,
  type CompleteArtwork,
  type DetailChanges,
  type Kind,
} from "@/lib/completeArtwork";
import { isUnanswered, refusedKind } from "@/features/adding/sending/refusals";
import { toAddress } from "@/lib/navigation/addressText";
import { folderName, parentOf } from "@/lib/wallSections";
import { ADDRESS } from "./api";
import type { CropParts } from "@/features/adding/crop/geometry";

/** A folder on the disk or a new one, or the art root, whose path is empty. */
export interface FolderToChoose {
  path: string;
  /** Of the artwork in it and below it. Null for the art root. */
  count: number | null;
  /** Null: it follows the folder around it. */
  mark: Kind | null;
  /** Its mark, or else the one around it. Null: nobody marked any of them. */
  kind: Kind | null;
  /** It is made when the picture is added, and only this page knows of it. */
  isNew?: boolean;
}

/** Whether no artwork is in a folder, so that what it holds can still be said. The art
 * root is no such folder: one picture does not decide what the whole library is. */
export const isNewOrEmpty = ({ path, count }: FolderToChoose) =>
  path !== "" && count === 0;

/** As much as the server reads. A title or a name that long is not right anyway. */
const MOST_LETTERS = 500;

const isKindOrNull = (value: unknown): value is Kind | null =>
  value === null || isKind(value);

export function isFolderToChoose(value: unknown): value is FolderToChoose {
  return (
    isRecord(value) &&
    typeof value.path === "string" &&
    (value.count === null || isCount(value.count)) &&
    isKindOrNull(value.mark) &&
    isKindOrNull(value.kind)
  );
}

function isFolders(value: unknown): value is { folders: FolderToChoose[] } {
  return (
    isRecord(value) &&
    Array.isArray(value.folders) &&
    value.folders.every(isFolderToChoose)
  );
}

export async function requestFoldersToChoose(
  signal: AbortSignal,
): Promise<FolderToChoose[]> {
  const { folders } = await requestValidated(
    `${ADDRESS}/folders`,
    { signal },
    isFolders,
  );
  return folders;
}

/** What comes of a name for a new folder. */
export interface NamedFolder {
  name: string;
  /** Why it cannot be used. */
  problem: string | null;
  /** The new one, or the one that is there already. Null with a problem. */
  folder: FolderToChoose | null;
}

function isNamedFolder(
  value: unknown,
): value is NamedFolder & { is_new: boolean } {
  return (
    isRecord(value) &&
    typeof value.name === "string" &&
    isNullableString(value.problem) &&
    (value.folder === null || isFolderToChoose(value.folder)) &&
    typeof value.is_new === "boolean"
  );
}

/** Ask what a new folder in another one would be called. It is not made. */
export async function requestNamedFolder(
  parent: string,
  typed: string,
  signal?: AbortSignal,
): Promise<NamedFolder> {
  const inside = parent && toAddress(parent);
  const name = toAddress(typed.slice(0, MOST_LETTERS));
  const { is_new: isNew, ...named } = await requestValidated(
    `${ADDRESS}/folder-name?folder=${inside}&name=${name}`,
    { signal },
    isNamedFolder,
  );
  return { ...named, folder: named.folder && { ...named.folder, isNew } };
}

export interface NameToGet {
  name: string;
  /** The name itself is taken in that folder. */
  numbered: boolean;
}

function isNameToGet(value: unknown): value is NameToGet {
  return (
    isRecord(value) &&
    typeof value.name === "string" &&
    typeof value.numbered === "boolean"
  );
}

/** What the name of the file is made of, as it was typed. */
export interface TypedName {
  title: string;
  artist: string;
  year: string;
}

/** Ask what a picture would be called in a folder, or without one, in any. */
export function requestName(
  id: string,
  folder: string | null,
  typed: TypedName,
  cropped: boolean,
  signal: AbortSignal,
): Promise<NameToGet> {
  const told = Object.entries({ ...typed, ...(folder !== null && { folder }) })
    .map(([name, text]) => {
      const most = name === "folder" ? text : text.slice(0, MOST_LETTERS);
      return `${name}=${most ? toAddress(most) : ""}`;
    })
    .join("&");
  return requestValidated(
    `${ADDRESS}/${id}/name?cropped=${cropped}&${told}`,
    { signal },
    isNameToGet,
  );
}

export interface SavedPicture {
  artwork: CompleteArtwork;
  /** It was there before, so nothing was added. */
  already: boolean;
  /** It was missing, and is back. */
  returned: boolean;
  /** It waits for the Curator. */
  waits: boolean;
}

function isSavedPicture(value: unknown): value is SavedPicture {
  return (
    isRecord(value) &&
    isCompleteArtwork(value.artwork) &&
    typeof value.already === "boolean" &&
    typeof value.returned === "boolean" &&
    typeof value.waits === "boolean"
  );
}

/** The details that the user changed, with the results that they came from. */
export interface ChangedDetails {
  changes: DetailChanges;
  found: object;
}

/** A browser refuses more than 64 KiB for a page that is left. */
const MOST_KEPT_ALIVE = 60_000;

/** Add a picture to a folder, whole without a crop. Without a kind, what it is follows
 * the folder. A new or empty one is marked with what the user said that it holds. A work
 * that returns keeps the kind that it had, unless the user changed that. */
export function savePicture(
  id: string,
  folder: FolderToChoose,
  holds: Kind | null,
  { changes: { kind, ...details }, found }: ChangedDetails,
  crop: CropParts | null,
  returns: boolean,
): Promise<SavedPicture> {
  const body = JSON.stringify({
    ...(folder.isNew
      ? { folder: parentOf(folder.path), new_folder: folderName(folder.path) }
      : { folder: folder.path }),
    ...(isNewOrEmpty(folder) && { holds }),
    // Undefined is left out.
    ...((returns || !isNewOrEmpty(folder)) && { kind }),
    crop,
    returns,
    details: { ...details, found },
  });
  return requestValidated(
    `${ADDRESS}/${id}/save`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      // It goes on when the page is left meanwhile.
      keepalive: new Blob([body]).size <= MOST_KEPT_ALIVE,
    },
    isSavedPicture,
  );
}

/** What a problem with saving is about, where the page tells it. */
export interface SavingProblem {
  about: "folder" | "kind" | "holds" | "file";
  message: string;
  /** Whether it was added is not known. */
  unanswered: boolean;
}

const ABOUT: Partial<Record<string, SavingProblem["about"]>> = {
  "kind-missing": "kind",
  "holds-missing": "holds",
  "known-otherwise": "file",
  "own-disk-full": "file",
  "crop-refused": "file",
};

/** The browser showed the picture on its side while it was cropped, so what was chosen
 * is another part of it. */
export class TurnedSinceError extends Error {}

/** Tell why a picture was not saved, in the server's words if it told. */
export function savingProblemOf(error: unknown): SavingProblem {
  if (error instanceof TurnedSinceError) {
    return {
      about: "file",
      message:
        "This picture was on its side while you cropped it. Go back and crop it again.",
      unanswered: false,
    };
  }
  if (isUnanswered(error)) {
    return {
      about: "file",
      message:
        "The connection dropped before Artwall could answer, so the picture may be on your wall already. Try again: it is never added twice.",
      unanswered: true,
    };
  }
  const kind = refusedKind(error);
  const detail = error instanceof RequestError ? error.detail : null;
  if (kind && isRecord(detail) && typeof detail.message === "string") {
    const about = ABOUT[kind] ?? "folder";
    return { about, message: detail.message, unanswered: false };
  }
  return {
    about: "file",
    message: "Something went wrong in Artwall. Its log may tell more.",
    unanswered: false,
  };
}

/** The work that a picture became, with where the user put it. */
export interface AddedPicture extends SavedPicture {
  folder: string;
  /** An answer about it got lost before this one. */
  afterLostAnswer: boolean;
}

/** What the page of the work says about a picture that was just added. */
export interface AddedWords {
  title: string;
  note: string | null;
}

export function addedWords({
  already,
  returned,
  afterLostAnswer,
  waits,
  folder,
}: AddedPicture): AddedWords {
  if (already) {
    return {
      title: "It was added already",
      note: afterLostAnswer ? "Just before the connection dropped." : null,
    };
  }
  const where = folder ? `“${folderName(folder)}”` : "your art folder";
  return {
    title: returned ? `It is back, in ${where}` : `Added to ${where}`,
    note: waits ? "The Curator looks at it soon." : null,
  };
}
