/** What the server tells the user: a code with values, which the page has words for. */

import { isRecord } from "./guards";
import { codeWords, isToldCode, type ToldCode } from "./language/codes/list";
import type { SharedMessages } from "./language/messages";

/** A code that this page may not know: after an update of Artwall, a page that is still
 * open meets codes of the newer server. */
export type Told = ToldCode | { code: string; values: object };

export function isTold(value: unknown): value is Told {
  return (
    isRecord(value) &&
    typeof value.code === "string" &&
    isRecord(value.values)
  );
}

export function inPlainWords(told: Told, messages: SharedMessages): string {
  return isToldCode(told)
    ? codeWords(told, messages.codes)
    : messages.requests.newerCode;
}

/** What Artwall kept: a code, or a sentence of an earlier Artwall that no code stands
 * for. */
export type Kept = Told | string;

export const isKept = (value: unknown): value is Kept =>
  typeof value === "string" || isTold(value);

/** What was kept as a sentence shows as it is, in English. */
export const keptWords = (kept: Kept, messages: SharedMessages): string =>
  typeof kept === "string" ? kept : inPlainWords(kept, messages);
