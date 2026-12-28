/** Why a picture was not saved: what it is about, to keep until it is shown, and its
 * words. */

import { isUnanswered } from "@/features/adding/sending/refusals";
import { codeWords, type ToldCode } from "@/lib/language/codes/list";
import type { SharedMessages } from "@/lib/language/messages";
import { toldBy } from "@/lib/requestErrors";
import type { AddingWords } from "./language/messages";

/** What a problem with saving is about, where the page tells it. */
export interface SavingProblem {
  about: "folder" | "kind" | "holds" | "file";
  what: ToldCode | "no-answer" | "turned-since" | "failed";
}

/** Every other problem that the server tells is about the folder. */
const ABOUT: Partial<
  Record<ToldCode["code"], SavingProblem["about"]>
> = {
  "kind-missing": "kind",
  "holds-missing": "holds",
  "known-otherwise": "file",
  "own-disk-full": "file",
  "crop-refused": "file",
};

/** The browser showed the picture on its side while it was cropped, so what was chosen
 * is another part of it. */
export class TurnedSinceError extends Error {}

/** Tell why a picture was not saved. */
export function savingProblemOf(error: unknown): SavingProblem {
  if (error instanceof TurnedSinceError) {
    return { about: "file", what: "turned-since" };
  }
  if (isUnanswered(error)) {
    return { about: "file", what: "no-answer" };
  }
  const told = toldBy(error);
  return told
    ? { about: ABOUT[told.code] ?? "folder", what: told }
    : { about: "file", what: "failed" };
}

export function savingProblemWords(
  { what }: SavingProblem,
  { problem }: AddingWords,
  { codes }: SharedMessages,
): string {
  switch (what) {
    case "turned-since":
      return problem.turnedSince;
    case "no-answer":
      return problem.maybeSaved;
    case "failed":
      return problem.failed;
    default:
      return codeWords(what, codes);
  }
}
