/** How far the first-time setup is, which the server keeps. */

import { isRecord, isStringArray, requestValidated } from "@/lib/api";

const ADDRESS = "/api/first-setup";

export const STEPS = [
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
}

const isStep = (value: unknown): value is Step =>
  STEPS.some((step) => step === value);

function isSetupProgress(value: unknown): value is SetupProgress {
  return (
    isRecord(value) &&
    typeof value.finished === "boolean" &&
    (value.step === null || isStep(value.step)) &&
    isStringArray(value.tried)
  );
}

export function requestProgress(signal: AbortSignal): Promise<SetupProgress> {
  return requestValidated(ADDRESS, { signal }, isSetupProgress);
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
