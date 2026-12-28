/** What the server tells the user: a code with values, which the page has words for.
 * Parts that have not moved to codes yet tell words. */

import { codeWords, isToldCode, type ToldCode } from "./language/codes/list";
import { sharedMessages, type SharedMessages } from "./language/messages";

export type Told = string | ToldCode;

export function isTold(value: unknown): value is Told {
  return typeof value === "string" || isToldCode(value);
}

/** Without messages it is in English, for parts whose words have not moved yet. */
export function inPlainWords(
  told: Told,
  messages: SharedMessages = sharedMessages.en,
): string {
  return typeof told === "string" ? told : codeWords(told, messages.codes);
}
