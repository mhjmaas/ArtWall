import { STEPS, type Step } from "./api";

/** A step that asks something, unlike the works that the Curator tries first. */
export type AskingStep = Exclude<Step, "tried">;

/** Which step it is, and of how many. */
export interface StepPlace {
  number: number;
  count: number;
}

/** The language is only one of the steps for somebody who was asked for it. */
export function placeOfStep(
  step: AskingStep,
  asksLanguage: boolean,
): StepPlace {
  const steps = STEPS.filter(
    (one) => one !== "tried" && (asksLanguage || one !== "language"),
  );
  return { number: steps.indexOf(step) + 1, count: steps.length };
}
