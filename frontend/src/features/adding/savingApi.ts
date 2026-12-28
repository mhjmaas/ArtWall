/** The folders to choose from, the name that a picture gets there, and saving it. */

import type { Language } from "@/lib/language/language";
import { requestValidated } from "@/lib/api";
import { isCount, isRecord, isStringArray } from "@/lib/guards";
import { isToldCode, type ToldCode } from "@/lib/language/codes/list";
import {
  isCompleteArtwork,
  isKind,
  type CompleteArtwork,
  type DetailChanges,
  type Kind,
} from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";
import { folderName, parentOf } from "@/lib/folderPaths";
import { ADDRESS } from "./api";
import type { CropParts } from "@/features/adding/crop/geometry";
import type { AddingWords } from "./language/messages";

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
  problem: ToldCode | null;
  /** The new one, or the one that is there already. Null with a problem. */
  folder: FolderToChoose | null;
}

function isNamedFolder(
  value: unknown,
): value is NamedFolder & { is_new: boolean } {
  return (
    isRecord(value) &&
    typeof value.name === "string" &&
    (value.problem === null || isToldCode(value.problem)) &&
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

/** Ask what a picture would be called in a folder, or without one, in any. The language is
 * that of the form. */
export function requestName(
  id: string,
  folder: string | null,
  typed: TypedName,
  cropped: boolean,
  language: Language,
  signal: AbortSignal,
): Promise<NameToGet> {
  const told = Object.entries({ ...typed, ...(folder !== null && { folder }) })
    .map(([name, text]) => {
      const most = name === "folder" ? text : text.slice(0, MOST_LETTERS);
      return `${name}=${most ? toAddress(most) : ""}`;
    })
    .join("&");
  return requestValidated(
    `${ADDRESS}/${id}/name?cropped=${cropped}&language=${language}&${told}`,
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
  /** The names of the artists whom saving it made one, or none. */
  one_artist_now: string[];
}

function isSavedPicture(value: unknown): value is SavedPicture {
  return (
    isRecord(value) &&
    isCompleteArtwork(value.artwork) &&
    typeof value.already === "boolean" &&
    typeof value.returned === "boolean" &&
    typeof value.waits === "boolean" &&
    isStringArray(value.one_artist_now)
  );
}

/** The details that the user changed, with the results that they came from. */
export interface ChangedDetails {
  changes: DetailChanges;
  found: object;
  /** That of what was typed. */
  language: Language;
  /** What the user said about the artist of a work that returns. */
  sameArtist: object | null;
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
  {
    changes: { kind, ...details },
    found,
    language,
    sameArtist,
  }: ChangedDetails,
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
    details: { ...details, found, language, same_artist: sameArtist },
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

/** The work that a picture became, with where the user put it. */
export interface AddedPicture extends SavedPicture {
  folder: string;
  /** An answer about it got lost before this one. */
  afterLostAnswer: boolean;
}

/** What the page of the work says about a picture that was just added. */
export interface AddedWords {
  title: string;
  notes: string[];
}

export function addedWords(
  {
    already,
    returned,
    afterLostAnswer,
    waits,
    folder,
    one_artist_now: artists,
  }: AddedPicture,
  { added }: AddingWords,
): AddedWords {
  if (already) {
    return {
      title: added.already,
      notes: afterLostAnswer ? [added.beforeLostAnswer] : [],
    };
  }
  return {
    title: (returned ? added.returned : added.to)(folderName(folder)),
    notes: [
      ...(artists.length > 0 ? [added.oneArtist(artists)] : []),
      ...(waits ? [added.waits] : []),
    ],
  };
}
