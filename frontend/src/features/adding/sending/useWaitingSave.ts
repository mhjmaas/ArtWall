import { useRef, useState } from "react";
import type { ReceivedPicture } from "@/features/adding/api";
import type { ChosenPicture } from "@/features/adding/usePictureToAdd";

export interface WaitingSave {
  /** Saving waits for the picture, and can still be stopped. */
  waits: boolean;
  /** Wait until the picture arrived and nothing holds the save. Fails when it is
   * stopped before that. */
  untilArrived: () => Promise<ReceivedPicture>;
  /** Have saving wait after the picture arrived too, until it is released. */
  hold: () => void;
  release: () => void;
  /** Do not save it once the picture arrives. Tells whether it was still waited for:
   * after that, saving it cannot be stopped. */
  stopWaiting: () => boolean;
}

/** The part of saving that comes before the server has the picture. */
export function useWaitingSave(chosen: ChosenPicture): WaitingSave {
  const waitingRef = useRef<AbortController | null>(null);
  const [waits, setWaits] = useState(false);
  const holdRef = useRef<{ over: Promise<void>; end: () => void } | null>(null);
  const untilFree = async () => {
    while (holdRef.current) {
      await holdRef.current.over;
    }
  };
  return {
    waits,
    untilArrived: async () => {
      const waiting = new AbortController();
      waitingRef.current = waiting;
      setWaits(true);
      try {
        return await chosen.startSaving(waiting.signal, untilFree);
      } finally {
        // Another save may wait since.
        if (waitingRef.current === waiting) {
          waitingRef.current = null;
          setWaits(false);
        }
      }
    },
    hold: () => {
      if (!holdRef.current) {
        let end = (): void => undefined;
        const over = new Promise<void>((resolve) => {
          end = resolve;
        });
        holdRef.current = { over, end };
      }
    },
    release: () => {
      const held = holdRef.current;
      holdRef.current = null;
      held?.end();
    },
    stopWaiting: () => {
      const waiting = waitingRef.current;
      waitingRef.current = null;
      setWaits(false);
      waiting?.abort();
      return waiting !== null;
    },
  };
}
