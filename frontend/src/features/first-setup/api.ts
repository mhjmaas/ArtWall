/** How far the first-time setup is, which the server keeps. */

import { requestValidated } from "@/lib/api";
import { isNullableString, isRecord, isStringArray } from "@/lib/guards";

const ADDRESS = "/api/first-setup";

export const STEPS = [
  "language",
  "folders",
  "frame",
  "model",
  "sources",
  "lists",
  "ready",
  "tried",
] as const;
export type Step = (typeof STEPS)[number];

export interface SetupProgress {
  finished: boolean;
  /** Null until the setup was opened once. */
  step: Step | null;
  /** The works that the Curator tried first. */
  tried: string[];
  /** The language is a step of it. Somebody who chose one before is not asked. */
  asks_language: boolean;
}

const isStep = (value: unknown): value is Step =>
  STEPS.some((step) => step === value);

function isSetupProgress(value: unknown): value is SetupProgress {
  return (
    isRecord(value) &&
    typeof value.finished === "boolean" &&
    (value.step === null || isStep(value.step)) &&
    isStringArray(value.tried) &&
    typeof value.asks_language === "boolean"
  );
}

export function requestProgress(signal: AbortSignal): Promise<SetupProgress> {
  return requestValidated(ADDRESS, { signal }, isSetupProgress);
}

/** Ask for the folder that the only picture was added to in Artwall, which is empty for
 * the art root. Null when it was copied, or when there are others. */
export async function requestAddedTo(
  signal: AbortSignal,
): Promise<string | null> {
  const { added_to: folder } = await requestValidated(
    `${ADDRESS}/art`,
    { signal },
    (value): value is { added_to: string | null } =>
      isRecord(value) && isNullableString(value.added_to),
  );
  return folder;
}

/** Keep the step that the user is at. */
export function saveStep(step: Step): Promise<SetupProgress> {
  return requestValidated(
    `${ADDRESS}/step`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ step }),
    },
    isSetupProgress,
  );
}

/** Keep that the setup is finished. */
export function finishSetup(): Promise<SetupProgress> {
  return requestValidated(`${ADDRESS}/finish`, { method: "POST" }, isSetupProgress);
}

/** Let the Curator try a few works from different folders, and then wait. */
export function tryFewWorks(): Promise<SetupProgress> {
  return requestValidated(`${ADDRESS}/try`, { method: "POST" }, isSetupProgress);
}
