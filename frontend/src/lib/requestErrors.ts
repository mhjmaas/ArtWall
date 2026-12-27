/** Requests that failed, and why, in words for the user. */

import { isRecord } from "./guards";
import { inPlainWords, isTold } from "./told";

/** A request that the server answered with an error. */
export class RequestError extends Error {
  constructor(
    readonly status: number,
    /** What the server told about it: words, or a list of problems. */
    readonly detail: unknown,
  ) {
    super(`Request failed (${status})`);
  }

  /** Why, in the server's words, if it told. */
  get reason(): string | null {
    return isTold(this.detail) ? inPlainWords(this.detail) : null;
  }
}

/** Read what the server told about each field of a form that it did not accept. */
export function fieldProblems(error: unknown): Partial<Record<string, string>> {
  const problems: Partial<Record<string, string>> = {};
  if (error instanceof RequestError && Array.isArray(error.detail)) {
    for (const problem of error.detail as unknown[]) {
      if (isRecord(problem) && Array.isArray(problem.loc)) {
        const field: unknown = problem.loc.at(-1);
        if (typeof field === "string" && typeof problem.msg === "string") {
          problems[field] = problem.msg;
        }
      }
    }
  }
  return problems;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** Why a request failed, in the server's words if it told. */
export function reasonOf(error: unknown): string {
  return (error instanceof RequestError && error.reason) || errorMessage(error);
}
