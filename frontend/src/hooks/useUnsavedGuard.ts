import { useEffect, useRef, useState } from "react";
import { formBehindSources, guardMoves, historyIndex } from "@/lib/navigation/historyEntry";

export interface UnsavedGuard {
  /** The question is open. */
  asking: boolean;
  /** Leave at once when nothing is lost, and ask first otherwise. */
  requestLeave: () => void;
  /** Do something else that drops the changes, under the same question. */
  requestInstead: (action: () => void) => void;
  keepEditing: () => void;
  discard: () => void;
}

/**
 * Ask before unsaved changes are lost. Browsers only tell of Back and Forward once
 * they have happened, so those are undone first and done again after the answer.
 */
export function useUnsavedGuard(
  unsaved: boolean,
  onLeave: () => void,
  /** The question is about to open, on the page that has the changes. */
  onAsk?: () => void,
): UnsavedGuard {
  // How far the user was going in the browser's history, or what else they wanted.
  const [leaving, setLeaving] = useState<
    { steps: number } | { action: () => void } | null
  >(null);
  const allowedRef = useRef(false);
  const onAskRef = useRef(onAsk);
  onAskRef.current = onAsk;

  useEffect(() => {
    if (!unsaved) {
      setLeaving(null);
      return;
    }
    allowedRef.current = false;
    const index = historyIndex();
    let undoing: number | null = null;
    const release = guardMoves(() => {
      if (allowedRef.current) {
        return false;
      }
      const position = historyIndex();
      if (undoing === null) {
        const overForm = position === index + 1 && formBehindSources() !== null;
        if (position === index || overForm) {
          // The form waits behind the metadata sources, so nothing is lost.
          return false;
        }
        undoing = position - index;
        window.history.go(-undoing);
      } else {
        onAskRef.current?.();
        setLeaving({ steps: undoing });
        undoing = null;
      }
      return true;
    });
    const askBrowser = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", askBrowser);
    return () => {
      release();
      window.removeEventListener("beforeunload", askBrowser);
    };
  }, [unsaved]);

  const requestInstead = (action: () => void) =>
    unsaved ? setLeaving({ action }) : action();

  return {
    asking: unsaved && leaving !== null,
    requestLeave: () => requestInstead(onLeave),
    requestInstead,
    keepEditing: () => setLeaving(null),
    discard: () => {
      // The way out may be a navigation, which closes the form once it gets there.
      allowedRef.current = true;
      if (leaving && "steps" in leaving) {
        window.history.go(leaving.steps);
      } else {
        setLeaving(null);
        leaving?.action();
      }
    },
  };
}
