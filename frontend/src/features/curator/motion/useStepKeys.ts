import { useState } from "react";
import type { Step } from "@/lib/curatorStep";

interface Known {
  steps: Step[];
  keys: number[];
}

const isSame = (one: Step, other: Step | undefined) =>
  one.failed === other?.failed &&
  JSON.stringify(one.told) === JSON.stringify(other.told);

/** Give the steps that were there before the same keys, once the oldest are left out
 * and new ones follow. */
function follow({ steps: before, keys }: Known, steps: Step[]): Known {
  let left = 0;
  while (
    before.slice(left).some((step, index) => !isSame(step, steps[index]))
  ) {
    left += 1;
  }
  const kept = keys.slice(left);
  const next = (keys.at(-1) ?? -1) + 1;
  return {
    steps,
    keys: steps.map((_, index) => kept[index] ?? next + index - kept.length),
  };
}

/** A key for each of the latest steps, which stays with it as more steps come. The same
 * step can be taken twice, so its words do not tell it apart. */
export function useStepKeys(steps: Step[]): number[] {
  const [known, setKnown] = useState<Known>(() =>
    follow({ steps: [], keys: [] }, steps),
  );
  if (known.steps === steps) {
    return known.keys;
  }
  const now = follow(known, steps);
  setKnown(now);
  return now.keys;
}
