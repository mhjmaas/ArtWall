import { useEffect, useRef } from "react";
import { requestIsReadOnly } from "@/features/adding/api";

/** Looking writes in the art folder, so it only happens while somebody is there. Else a
 * wall that is always open would keep the disk of a NAS awake. */
const OLD_MS = 5 * 60_000;
const BRIEF_MS = 3000;
/** Without an answer, the next sign of life after this asks again. */
const RETRY_MS = 15_000;
const SIGNS_OF_LIFE = [
  "pointermove",
  "pointerdown",
  "keydown",
  "dragenter",
] as const;

export interface WriteCheck {
  /** What was found out last. As long as nothing is known, Artwall can write. */
  isReadOnly: () => boolean;
  /** Look again now. Fails when Artwall does not answer. */
  look: () => Promise<boolean>;
  /** Look again, but not for so long that a user would wonder. */
  lookBriefly: () => Promise<void>;
}

/**
 * Know whether Artwall can only read the art folder before the user presses "Add a
 * picture", because the choice of a file only opens right after a press. So the page
 * asks when a page that offers it opens, and now and then.
 */
export function useWriteCheck(canStart: boolean): WriteCheck {
  const readOnlyRef = useRef(false);
  const askedRef = useRef(-Infinity);
  const turnRef = useRef(0);

  const look = async () => {
    askedRef.current = performance.now();
    turnRef.current += 1;
    const turn = turnRef.current;
    const readOnly = await requestIsReadOnly();
    if (turn === turnRef.current) {
      readOnlyRef.current = readOnly;
    }
    return readOnly;
  };

  useEffect(() => {
    if (!canStart) {
      return;
    }
    const lookIfOld = () => {
      if (performance.now() - askedRef.current > OLD_MS) {
        // Without an answer the last one counts, and saving tells what is wrong.
        look().catch(() => {
          askedRef.current = performance.now() - OLD_MS + RETRY_MS;
        });
      }
    };
    if (readOnlyRef.current) {
      // It may have been allowed since.
      askedRef.current = -Infinity;
    }
    lookIfOld();
    for (const sign of SIGNS_OF_LIFE) {
      window.addEventListener(sign, lookIfOld, { passive: true });
    }
    return () => {
      for (const sign of SIGNS_OF_LIFE) {
        window.removeEventListener(sign, lookIfOld);
      }
    };
  }, [canStart]);

  return {
    isReadOnly: () => readOnlyRef.current,
    look,
    lookBriefly: () =>
      new Promise((resolve) => {
        const done = () => resolve();
        window.setTimeout(done, BRIEF_MS);
        look().then(done, done);
      }),
  };
}
