/** The folders to choose from, the name that a picture gets there, and saving it. */

import {
  isCount,
  isRecord,
  RequestError,
  requestValidated,
} from "@/lib/api";
import {
  isCompleteArtwork,
  isKind,
  type CompleteArtwork,
  type Kind,
} from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";
import { folderName } from "@/lib/wallSections";
import { ADDRESS } from "./api";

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

/** Ask what a picture would be called in a folder, or without one, in any. */
export function requestName(
  id: string,
  folder: string | null,
  signal: AbortSignal,
): Promise<NameToGet> {
  const where =
    folder === null ? "" : `?folder=${folder ? toAddress(folder) : ""}`;
  return requestValidated(
    `${ADDRESS}/${id}/name${where}`,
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

/** Add a picture to a folder. With null, what it is follows the folder. */
export function savePicture(
  id: string,
  folder: string,
  kind: Kind | null,
): Promise<SavedPicture> {
  return requestValidated(
    `${ADDRESS}/${id}/save`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder, kind }),
      // It goes on when the page is left meanwhile.
      keepalive: true,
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

const ABOUT_FILE = ["missing-work", "own-disk-full"];

/** Tell why a picture was not saved, in the server's words if it told. */
export function savingProblemOf(error: unknown): SavingProblem {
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

