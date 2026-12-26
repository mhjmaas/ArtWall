/** The folders to choose from, the name that a picture gets there, and saving it. */

import { isCount, isRecord, RequestError, requestValidated } from "@/lib/api";
import {
  isCompleteArtwork,
  isKind,
  type CompleteArtwork,
  type DetailChanges,
  type Kind,
} from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";
import { folderName } from "@/lib/wallSections";
import { ADDRESS } from "./api";
import type { CropParts } from "@/features/adding/crop/geometry";

/** A folder on the disk that has artwork, or the art root, whose path is empty. */
export interface FolderToChoose {
  path: string;
  /** Null for the art root. */
  count: number | null;
  /** Null: it follows the folder around it. */
  mark: Kind | null;
  /** Its mark, or else the one around it. Null: nobody marked any of them. */
  kind: Kind | null;
}

const isKindOrNull = (value: unknown): value is Kind | null =>
  value === null || isKind(value);

function isFolderToChoose(value: unknown): value is FolderToChoose {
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

/** As much as the server reads. A title or a name that long is not right anyway. */
const MOST_LETTERS = 500;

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
  /** It waits for the Curator. */
  waits: boolean;
}

function isSavedPicture(value: unknown): value is SavedPicture {
  return (
    isRecord(value) &&
    isCompleteArtwork(value.artwork) &&
    typeof value.already === "boolean" &&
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
 * the folder. */
export function savePicture(
  id: string,
  folder: string,
  { changes: { kind = null, ...details }, found }: ChangedDetails,
  crop: CropParts | null,
): Promise<SavedPicture> {
  const body = JSON.stringify({
    folder,
    kind,
    crop,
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
  about: "folder" | "kind" | "file";
  message: string;
  /** Whether it was added is not known. */
  unanswered: boolean;
}

const ABOUT_FILE = ["missing-work", "own-disk-full", "crop-refused"];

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
  if (!(error instanceof RequestError)) {
    return {
      about: "file",
      message:
        "The connection dropped before Artwall could answer, so the picture may be on your wall already. Try again: it is never added twice.",
      unanswered: true,
    };
  }
  const { detail } = error;
  if (
    isRecord(detail) &&
    typeof detail.kind === "string" &&
    typeof detail.message === "string"
  ) {
    const about =
      detail.kind === "kind-missing"
        ? "kind"
        : ABOUT_FILE.includes(detail.kind)
          ? "file"
          : "folder";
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
}

/** What the page of the work says about it. */
export function addedWords({ already, waits, folder }: AddedPicture): string {
  if (already) {
    return "It was added already.";
  }
  const where = folder ? `“${folderName(folder)}”` : "your art folder";
  return `Added to ${where}.${waits ? " The Curator looks at it soon." : ""}`;
}
