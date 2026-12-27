/** What the server tells the user: a code with values, which the page has words for.
 * Parts that have not moved to codes yet tell words, or words with a time for {time}. */

import { codeWords, isToldCode, type ToldCode } from "./language/codes/list";
import { sharedMessages, type SharedMessages } from "./language/messages";
import { english } from "./language/writing";

export type Told = string | { text: string; time: number } | ToldCode;

export function isTold(value: unknown): value is Told {
  return (
    typeof value === "string" ||
    isToldCode(value) ||
    (typeof value === "object" &&
      value !== null &&
      "text" in value &&
      typeof value.text === "string" &&
      "time" in value &&
      typeof value.time === "number")
  );
}

/** In English: the old way, as in dates.ts. */
export const { clockTime } = english;

/** Without messages it is in English, for parts whose words have not moved yet. */
export function inPlainWords(
  told: Told,
  messages: SharedMessages = sharedMessages.en,
): string {
  if (typeof told === "string") {
    return told;
  }
  return "code" in told
    ? codeWords(told, messages.codes)
    : told.text.replace("{time}", clockTime(told.time));
}
