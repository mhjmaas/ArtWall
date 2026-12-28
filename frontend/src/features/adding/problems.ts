/** Why a picture cannot be added: what it is about, to keep until it is shown, and its
 * words. */

import { isUnanswered } from "@/features/adding/sending/refusals";
import {
  codeWords,
  wordsWithTitle,
  type ToldCode,
} from "@/lib/language/codes/list";
import type { SharedMessages } from "@/lib/language/messages";
import { RequestError, toldBy } from "@/lib/requestErrors";
import type { AddingWords } from "./language/messages";

/** With the file, only another one helps. The folder is where all pictures go, and the
 * way is how this one gets to Artwall. */
export type PictureProblem =
  | {
      about: "file";
      /** Sent away: the page lost the file, and the server the picture. */
      what: ToldCode | "sent-away";
    }
  | { about: "folder"; what: ToldCode }
  | {
      about: "way";
      /** Held back: something before Artwall does not let a file of this size through. */
      what: ToldCode | "no-answer" | "failed" | { heldBack: number };
    };

/** As the server has it, in backend/src/artwall/adding/limits.py. */
const MAX_BYTES = 200_000_000;
const MEGA = 1_000_000;

/** What the server refuses a picture with. */
const ABOUT: Partial<Record<string, PictureProblem["about"]>> = {
  "format-unknown": "file",
  "format-not-read": "file",
  "picture-damaged": "file",
  "picture-too-large": "file",
  "picture-over-limit": "file",
  "too-many-pixels": "file",
  "disk-almost-full": "way",
  "art-folder-empty": "folder",
};

/** Known before anything is sent, or null when the file is not too large. */
export function tooLarge(file: File): PictureProblem | null {
  return file.size > MAX_BYTES
    ? {
        about: "file",
        what: {
          code: "picture-too-large",
          values: {
            // Rounded up, so that it is never the limit itself.
            megabytes: Math.ceil(file.size / MEGA),
            most: MAX_BYTES / MEGA,
          },
        },
      }
    : null;
}

/** For a format that phones save and Artwall does not read. */
export const unreadable = (format: "HEIC" | "AVIF"): PictureProblem => ({
  about: "file",
  what: { code: "format-not-read", values: { format } },
});

/** The page went away since the picture was sent, and the file with it. */
export const SENT_AWAY: PictureProblem = { about: "file", what: "sent-away" };

/** Tell a refusal by Artwall, whose answers have a code, from any other failure. */
export function problemOf(
  error: unknown,
  /** Null when the page does not have it any more, and so does not send it. */
  file: File | null,
): PictureProblem {
  const told = toldBy(error);
  const about = told && ABOUT[told.code];
  if (told && about) {
    return { about, what: told };
  }
  if (isUnanswered(error)) {
    return { about: "way", what: "no-answer" };
  }
  if (error instanceof RequestError && error.status === 413 && file) {
    const heldBack = Math.max(1, Math.round(file.size / MEGA));
    return { about: "way", what: { heldBack } };
  }
  return { about: "way", what: "failed" };
}

export interface PictureProblemWords {
  title: string;
  advice: string;
  /** Said softly after the advice. */
  note?: string;
  /** All of it, for where there is no heading. */
  sentence: string;
}

export function pictureProblemWords(
  { what }: PictureProblem,
  { problem, noAnswer }: AddingWords,
  { codes }: SharedMessages,
): PictureProblemWords {
  const notArrived = (advice: string, sentence?: string) => ({
    title: problem.notArrived,
    advice,
    sentence: sentence ?? `${problem.notArrived}. ${advice}`,
  });
  switch (what) {
    case "sent-away": {
      const { title, advice } = problem.sentAway;
      return { title, advice, sentence: `${title}. ${advice}` };
    }
    case "no-answer":
      return notArrived(noAnswer, problem.notArrivedWithoutAnswer);
    case "failed":
      return notArrived(problem.failed);
  }
  if ("heldBack" in what) {
    const advice = problem.heldBack(what.heldBack);
    return notArrived(advice, advice);
  }
  const sentence = codeWords(what, codes);
  const words = wordsWithTitle(what, codes);
  return words ? { ...words, sentence } : notArrived(sentence, sentence);
}
