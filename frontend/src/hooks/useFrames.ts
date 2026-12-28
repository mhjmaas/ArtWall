import { useCallback, useEffect, useRef, useState } from "react";
import { useLanguage } from "./useLanguage";
import { asError } from "@/lib/requestErrors";
import {
  checkFrame,
  requestFrames,
  type Frame,
  type Household,
} from "@/lib/framesApi";

/** How often a page that is looked at asks what the Frames show, because the TV
 * may show something else by itself. */
const CHECK_MS = 60_000;

export interface Frames {
  /** Null until they have loaded. */
  household: Household | null;
  /** All connected Frames. */
  frames: Frame[];
  /** The one that sending goes to. */
  favorite: Frame | null;
  /** Why they could not be loaded. */
  problem: Error | null;
  /** Take what the server told after a change. */
  keep: (told: Household) => void;
  /** Ask what the server knows now. */
  reload: () => void;
  /** Have every Frame asked what it shows. Nobody waits for one that is off. */
  checkAll: () => void;
}

/** Follow the Frames. Their pictures and the favorite are the same on every device,
 * so the page asks for them again now and then. */
export function useFrames(): Frames {
  const [household, setHousehold] = useState<Household | null>(null);
  const [problem, setProblem] = useState<Error | null>(null);
  const checkedAtRef = useRef(0);

  const keep = useCallback((told: Household) => {
    setProblem(null);
    // Answers may arrive in another order than the server gave them.
    setHousehold((latest) =>
      latest && latest.told_at > told.told_at ? latest : told,
    );
  }, []);

  const reload = useCallback(() => {
    requestFrames().then(keep, (reason: unknown) =>
      setProblem(asError(reason)),
    );
  }, [keep]);

  const checkAll = useCallback(() => {
    checkedAtRef.current = Date.now();
    requestFrames().then(
      (told) => {
        keep(told);
        for (const { id } of told.frames) {
          // What a Frame does not answer is in what the server tells.
          checkFrame(id, false).then(keep, () => undefined);
        }
      },
      (reason: unknown) => setProblem(asError(reason)),
    );
  }, [keep]);

  // The work that a Frame shows has another title in another language.
  const { served } = useLanguage();
  const loadedInRef = useRef(served);
  useEffect(() => {
    if (loadedInRef.current !== served) {
      loadedInRef.current = served;
      reload();
    }
  }, [served, reload]);

  useEffect(() => {
    checkAll();
    const checkInView = () => {
      const passed = Date.now() - checkedAtRef.current;
      // A little early counts too, because timers are not exact.
      if (document.visibilityState === "visible" && passed >= 0.9 * CHECK_MS) {
        checkAll();
      }
    };
    const timer = window.setInterval(checkInView, CHECK_MS);
    document.addEventListener("visibilitychange", checkInView);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", checkInView);
    };
  }, [checkAll]);

  const frames = household?.frames ?? [];
  return {
    household,
    frames,
    favorite: frames.find(({ favorite }) => favorite) ?? null,
    problem,
    keep,
    reload,
    checkAll,
  };
}
