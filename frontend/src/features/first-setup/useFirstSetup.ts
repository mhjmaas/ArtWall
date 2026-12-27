import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import {
  finishSetup,
  requestProgress,
  saveStep,
  tryFewWorks,
  type SetupProgress,
  type Step,
} from "./api";

export interface FirstSetup {
  /** Null until it has loaded. */
  progress: SetupProgress | null;
  /** Why the last change was not saved. */
  problem: string | null;
  /** A change is on its way. */
  busy: boolean;
  /** Go to a step, which is kept for the next visit. */
  goTo: (step: Step) => void;
  /** Keep that the setup is finished, and tell whether that was saved. */
  finish: () => Promise<boolean>;
  /** Let the Curator try a few works, and show them. */
  tryFew: () => void;
}

/** Load how far the first-time setup is, and keep each change on the server. */
export function useFirstSetup(): FirstSetup {
  const [progress, setProgress] = useState<SetupProgress | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(0);
  // Settles once every change before the next one has its answer.
  const lastRef = useRef<Promise<unknown>>(Promise.resolve());

  useEffect(() => {
    const controller = new AbortController();
    requestProgress(controller.signal).then(setProgress, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setProblem(`The setup could not be loaded. ${reasonOf(reason)}`);
      }
    });
    return () => controller.abort();
  }, []);

  const change = async (request: () => Promise<SetupProgress>) => {
    setWaiting((count) => count + 1);
    // One after the other, or an earlier step could be the one that is kept.
    const answer = lastRef.current.then(request);
    const settled = answer.catch(() => undefined);
    lastRef.current = settled;
    try {
      const saved = await answer;
      // The page may be at a later step already.
      if (lastRef.current === settled) {
        setProgress(saved);
      }
      setProblem(null);
      return true;
    } catch (reason: unknown) {
      setProblem(reasonOf(reason));
      return false;
    } finally {
      setWaiting((count) => count - 1);
    }
  };

  return {
    progress,
    problem,
    busy: waiting > 0,
    goTo: (step) => {
      // At once, so that the page follows without waiting for the server.
      setProgress((latest) => latest && { ...latest, step });
      void change(() => saveStep(step));
    },
    finish: () => change(finishSetup),
    tryFew: () => void change(tryFewWorks),
  };
}
