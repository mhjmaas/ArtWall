import type { Step } from "./api";

/** A step that asks something, unlike the works that the Curator tries first. */
export type AskingStep = Exclude<Step, "tried">;

const AFTER_LANGUAGE: AskingStep[] = [
  "folders",
  "frame",
  "model",
  "sources",
  "lists",
  "ready",
];

/** Which step it is, and of how many. The language is only one of them for somebody who
 * was asked for it. */
export function placeOfStep(
  step: AskingStep,
  asksLanguage: boolean,
): { number: number; count: number } {
  const steps: AskingStep[] = asksLanguage
    ? ["language", ...AFTER_LANGUAGE]
    : AFTER_LANGUAGE;
  return { number: steps.indexOf(step) + 1, count: steps.length };
}
