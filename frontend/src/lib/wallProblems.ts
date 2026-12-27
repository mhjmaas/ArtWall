/** Why the wall or a scan has a problem, in words. */

import type { SharedMessages } from "./language/messages";
import { reasonOf } from "./requestErrors";
import { inPlainWords } from "./told";
import type { LoadProblem, ScanProblem } from "./wallState";

export function loadProblemText(
  { of, error }: LoadProblem,
  words: SharedMessages,
): string {
  return words.wall.notLoaded[of](reasonOf(error, words));
}

export function scanProblemText(
  problem: ScanProblem,
  words: SharedMessages,
): string {
  const { notStarted, notCompleted } = words.wall.scan;
  switch (problem.why) {
    case "told":
      return inPlainWords(problem.told, words);
    case "not-started":
      return notStarted;
    case "not-completed":
      return notCompleted(reasonOf(problem.error, words));
    case "unclear":
      return reasonOf(problem.error, words);
  }
}
