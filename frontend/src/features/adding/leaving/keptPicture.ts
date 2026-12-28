/**
 * The picture that is being added, kept in this browser beside the unsaved edits, so
 * that the user can go on with it when the page went away without asking. The picture
 * itself is only on the server.
 */

import { isFiniteNumber, isRecord } from "@/lib/guards";
import { languageKept, type Language } from "@/lib/language/language";
import { isKind, type Kind } from "@/lib/completeArtwork";
import {
  isFolderToChoose,
  type FolderToChoose,
} from "@/features/adding/savingApi";
import { WIDEST, type CropChoice } from "@/features/adding/crop/geometry";
import { requestPicture } from "@/features/adding/api";
import { refusedCode } from "@/features/adding/sending/refusals";

const KEY = "artwall-picture-to-add";
/** As the server makes them. It goes into an address. */
const ID = /^[0-9a-f]{32}$/;

export interface KeptPicture {
  id: string;
  /** When the user chose the file. */
  chosenAt: number;
  /** That of its form. */
  language: Language;
  /** The second step was open. */
  atWork: boolean;
  crop: CropChoice;
  folder: FolderToChoose | null;
  /** What the user said that a new or empty folder holds. */
  holds: Kind | null;
  /** The form with the details, which only whoever shows it can read. */
  form: unknown;
}

const isPart = (value: unknown): value is number =>
  isFiniteNumber(value) && value >= 0 && value <= 1;

function cropFrom(value: unknown): CropChoice {
  if (isRecord(value) && isRecord(value.crop)) {
    const { zoom, x, y } = value.crop;
    if (isFiniteNumber(zoom) && zoom >= 1 && isPart(x) && isPart(y)) {
      return { isOn: value.isOn === true, crop: { zoom, x, y } };
    }
  }
  return { isOn: false, crop: WIDEST };
}

/** Read what is kept. Another version of Artwall may have written it, so what does not
 * fit is left out. Null when there is nothing to go on with. */
export function readKept(): KeptPicture | null {
  let stored: unknown;
  try {
    stored = JSON.parse(window.localStorage.getItem(KEY) ?? "null");
  } catch {
    // Storage is blocked, or what is in it is damaged.
    return null;
  }
  if (
    !isRecord(stored) ||
    typeof stored.id !== "string" ||
    !ID.test(stored.id) ||
    !isFiniteNumber(stored.chosenAt)
  ) {
    return null;
  }
  const { id, chosenAt, atWork, crop, folder, holds, form } = stored;
  const language = languageKept(stored.language);
  return language && {
    id,
    chosenAt,
    language,
    atWork: atWork === true,
    crop: cropFrom(crop),
    folder: isFolderToChoose(folder) ? folder : null,
    holds: isKind(holds) ? holds : null,
    form,
  };
}

/** Whether there may be a picture to go on with. Only the server knows for sure. */
export const hasKept = () => readKept() !== null;

/** Keep a picture, written as JSON, in the place of the one before it. */
export function keep(written: string): void {
  try {
    window.localStorage.setItem(KEY, written);
  } catch {
    // Storage is blocked or full. Leaving still asks where the browser lets it.
  }
}

/** Forget what is kept: only of one picture, or whatever it is. */
export function forgetKept(id?: string): void {
  if (id !== undefined && readKept()?.id !== id) {
    // Another tab keeps its own by now.
    return;
  }
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    // Where storage is blocked, nothing is kept.
  }
}

/** The server does not have the picture any more, or it became a work. */
export const isGone = (error: unknown) => refusedCode(error) === "picture-gone";

/** Forget what is kept when the server does not have the picture any more. A press
 * can then open the choice of a file at once, which it cannot after a wait. */
export async function checkKept(): Promise<void> {
  const kept = readKept();
  if (kept) {
    try {
      await requestPicture(kept.id, kept.language);
    } catch (error: unknown) {
      // Without an answer it stays, because the page asks again.
      if (isGone(error)) {
        forgetKept(kept.id);
      }
    }
  }
}
