/** Requests that failed, and why, in words for the user. */

import { isRecord } from "./guards";
import { isToldCode } from "./language/codes/list";
import { sharedMessages, type SharedMessages } from "./language/messages";
import { inPlainWords, isTold, type Told } from "./told";

// Without messages, these are in English, for parts whose words have not moved yet.

/** A request that the server answered with an error. */
export class RequestError extends Error {
  constructor(
    readonly status: number,
    /** What the server told about it, or a list of what is wrong with each field. */
    readonly detail: unknown,
  ) {
    super(`Request failed (${status})`);
  }

  /** Why, in the server's words, if it told. */
  get reason(): string | null {
    return isTold(this.detail) ? inPlainWords(this.detail) : null;
  }
}

/** Read what the server told about each field of a form that it did not accept, to keep
 * until it is shown. A field can have words beside its code, for programmers. */
export function refusedFields(
  error: unknown,
  /** Only for a form whose words have not moved yet, which shows those. */
  wordsFirst = false,
): Partial<Record<string, Told>> {
  const refused: Partial<Record<string, Told>> = {};
  if (error instanceof RequestError && Array.isArray(error.detail)) {
    for (const problem of error.detail as unknown[]) {
      if (isRecord(problem) && Array.isArray(problem.loc)) {
        const field: unknown = problem.loc.at(-1);
        if (typeof field !== "string") {
          continue;
        }
        const oldWords = typeof problem.msg === "string" ? problem.msg : null;
        if (isToldCode(problem) && !(wordsFirst && oldWords !== null)) {
          refused[field] = problem;
        } else if (oldWords !== null) {
          refused[field] = oldWords;
        }
      }
    }
  }
  return refused;
}

/** The same in words for the user. */
export function fieldProblems(
  error: unknown,
  messages?: SharedMessages,
): Partial<Record<string, string>> {
  return inWords(refusedFields(error, messages === undefined), messages);
}

/** Say what was told about each field. */
export const inWords = (
  told: Partial<Record<string, Told>>,
  messages?: SharedMessages,
): Partial<Record<string, string>> =>
  Object.fromEntries(
    Object.entries(told).flatMap(([field, one]) =>
      one === undefined ? [] : [[field, inPlainWords(one, messages)]],
    ),
  );

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** Keep what was thrown until it is shown, so that its words follow the language. */
export function asError(thrown: unknown): Error {
  return thrown instanceof Error ? thrown : new Error(String(thrown));
}

/** Why a request failed: what the server told, or else that it did. */
export function reasonOf(
  error: unknown,
  messages: SharedMessages = sharedMessages.en,
): string {
  if (error instanceof RequestError) {
    return (
      (isTold(error.detail) && inPlainWords(error.detail, messages)) ||
      messages.requests.failed(error.status)
    );
  }
  return messages.requests.noAnswer(errorMessage(error));
}

/** The same for what can also be told in an answer to a request that went well. */
export const whyOf = (reason: Told | Error, messages: SharedMessages): string =>
  reason instanceof Error
    ? reasonOf(reason, messages)
    : inPlainWords(reason, messages);
