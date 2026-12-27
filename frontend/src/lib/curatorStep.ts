/** What the Curator did, one step at a time. */

import { isRecord } from "./guards";

export interface Step {
  /** In plain words, such as "Read the lists". */
  text: string;
  /** It did not work, so it is not shown as done. */
  failed: boolean;
}

export function isSteps(value: unknown): value is Step[] {
  return (
    Array.isArray(value) &&
    value.every(
      (step) =>
        isRecord(step) &&
        typeof step.text === "string" &&
        typeof step.failed === "boolean",
    )
  );
}
