import { useEffect, useRef, useState } from "react";
import { artworkBehindSetup, guardMoves, historyIndex } from "@/lib/navigation/historyEntry";

/** After this long, waiting is worth telling, and a second try no accident. */
const SLOW_MS = 300;

/** What to do about the changes when the user wants to go. */
export type Way =
  /** They are saved by now, so nothing is in the way. */
  | "go"
  | "ask"
  /** Something came up that the user has to see first. */
  | "stay";

export interface UnsavedGuard {
  /** The question is open. */
  asking: boolean;
  /** The user has been waiting for a while for changes to be saved on the way out. */
  waiting: boolean;
  /** Leave at once when nothing is lost, and ask first otherwise. */
  requestLeave: () => void;
  /** Do something else that drops the changes, under the same question. */
  requestInstead: (action: () => void) => void;
  keepEditing: () => void;
  discard: () => void;
}

interface GuardOptions {
  /** The question is about to open, on the page that has the changes. */
  onAsk?: () => void;
  /** Saves what is saved by leaving it, and tells what to do then. Without it, there is
   * nothing to do but ask. */
  settle?: () => Promise<Way>;
}

/** How far the user was going in the browser's history, or what else they wanted. */
type Leaving = { steps: number } | { action: () => void };

/**
 * Ask before unsaved changes are lost. Browsers only tell of Back and Forward once
 * they have happened, so those are undone first and done again after the answer.
 */
export function useUnsavedGuard(
  unsaved: boolean,
  onLeave: () => void,
  options: GuardOptions = {},
): UnsavedGuard {
  const [leaving, setLeaving] = useState<Leaving | null>(null);
  const [waiting, setWaiting] = useState(false);
  const allowedRef = useRef(false);
  const goneRef = useRef(false);
  const unsavedRef = useRef(unsaved);
  unsavedRef.current = unsaved;
  /** The way out that waits for the changes to be saved. */
  const triedRef = useRef<{ since: number } | null>(null);

  const go = (to: Leaving) => {
    // The way out may be a navigation, which closes the form once it gets there.
    allowedRef.current = true;
    if ("steps" in to) {
      window.history.go(to.steps);
    } else {
      setLeaving(null);
      to.action();
    }
  };
  const ask = (to: Leaving) => {
    options.onAsk?.();
    setLeaving(to);
  };
  const forgetTry = () => {
    triedRef.current = null;
    setWaiting(false);
  };
  const attempt = async (to: Leaving) => {
    const tried = triedRef.current;
    if (tried) {
      // Whoever does not want to wait can still go.
      if (performance.now() - tried.since > SLOW_MS) {
        ask(to);
      }
      return;
    }
    if (!unsavedRef.current) {
      // It was saved while Back or Forward was undone.
      go(to);
      return;
    }
    if (!options.settle) {
      ask(to);
      return;
    }
    const mine = { since: performance.now() };
    triedRef.current = mine;
    const slow = window.setTimeout(() => setWaiting(true), SLOW_MS);
    const way = await options.settle();
    window.clearTimeout(slow);
    // The user may have answered the question since.
    if (triedRef.current === mine) {
      forgetTry();
      if (way === "go") {
        go(to);
      } else if (way === "ask") {
        ask(to);
      }
    }
  };
  const attemptRef = useRef(attempt);
  attemptRef.current = attempt;
  useEffect(() => {
    goneRef.current = false;
    return () => {
      goneRef.current = true;
      triedRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!unsaved) {
      setLeaving(null);
      return;
    }
    allowedRef.current = false;
    const index = historyIndex();
    const inSetup = artworkBehindSetup() !== null;
    let undoing: number | null = null;
    let finished = false;
    const release = guardMoves(() => {
      if (allowedRef.current) {
        return false;
      }
      const position = historyIndex();
      if (undoing === null) {
        const setupOver =
          !inSetup && position > index && artworkBehindSetup() !== null;
        if (position === index || setupOver) {
          // The form waits behind Settings, so nothing is lost.
          return false;
        }
        undoing = position - index;
        window.history.go(-undoing);
      } else {
        const steps = undoing;
        undoing = null;
        if (finished) {
          release();
        }
        void attemptRef.current({ steps });
      }
      return true;
    });
    const askBrowser = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", askBrowser);
    return () => {
      finished = true;
      if (undoing === null || goneRef.current) {
        release();
      }
      window.removeEventListener("beforeunload", askBrowser);
    };
  }, [unsaved]);

  const requestInstead = (action: () => void) => {
    if (unsaved) {
      void attempt({ action });
    } else {
      action();
    }
  };

  return {
    asking: unsaved && leaving !== null,
    waiting,
    requestLeave: () => requestInstead(onLeave),
    requestInstead,
    keepEditing: () => {
      forgetTry();
      setLeaving(null);
    },
    discard: () => {
      forgetTry();
      if (leaving) {
        go(leaving);
      }
    },
  };
}
