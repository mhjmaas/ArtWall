/** What the Curator did, one step at a time. */

import { isRecord } from "./guards";
import { isTold, type Told } from "./told";

export interface Step {
  told: Told;
  /** It did not work, so it is not shown as done. */
  failed: boolean;
}

export function isSteps(value: unknown): value is Step[] {
  return (
    Array.isArray(value) &&
    value.every(
      (step) =>
        isRecord(step) &&
        isTold(step.told) &&
        typeof step.failed === "boolean",
    )
  );
}
