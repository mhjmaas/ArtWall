import { useState } from "react";
import type { Side } from "@/lib/motion";
import { STEPS, type Step } from "./api";

/** The side that the step came from: the right on the way on, and the left on the way
 * back. Null when nothing is to move, because it is the first that shows. */
export function useStepSide(
  /** Null until it is known. */
  step: Step | null,
): Side | null {
  const [last, setLast] = useState<{ step: Step | null; from: Side | null }>({
    step,
    from: null,
  });
  if (last.step !== step) {
    const from =
      last.step === null || step === null
        ? null
        : STEPS.indexOf(step) > STEPS.indexOf(last.step)
          ? "right"
          : "left";
    setLast({ step, from });
  }
  return last.from;
}
