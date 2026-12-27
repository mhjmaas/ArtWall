/** Requests that failed, and why, in words for the user. */

import { isRecord } from "./guards";
import { isToldCode } from "./language/codes/list";
import { sharedMessages, type SharedMessages } from "./language/messages";
import { inPlainWords, isTold } from "./told";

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

/** Read what the server told about each field of a form that it did not accept. A
 * field can have words beside its code, for programmers. Only a form whose words have
 * not moved yet shows those. */
export function fieldProblems(
  error: unknown,
  messages?: SharedMessages,
): Partial<Record<string, string>> {
  const problems: Partial<Record<string, string>> = {};
  if (error instanceof RequestError && Array.isArray(error.detail)) {
    for (const problem of error.detail as unknown[]) {
      if (isRecord(problem) && Array.isArray(problem.loc)) {
        const field: unknown = problem.loc.at(-1);
        if (typeof field !== "string") {
          continue;
        }
        const oldWords = typeof problem.msg === "string" ? problem.msg : null;
        if (isToldCode(problem) && (messages || oldWords === null)) {
          problems[field] = inPlainWords(problem, messages);
        } else if (oldWords !== null) {
          problems[field] = oldWords;
        }
      }
    }
  }
  return problems;
}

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
