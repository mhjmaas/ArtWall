import { useRef } from "react";
import {
  pushSetupLevel,
  replaceAddress,
  setupDepth,
} from "@/lib/navigation/historyEntry";
import { currentLocation, setupPath } from "@/lib/navigation/routing";
import type { SetupPlace, SetupWays } from "@/lib/navigation/setupPlace";
import type { FilterState } from "@/lib/wallState";

/**
 * Move through Settings, and keep the browser's history in step. Only the browser can
 * go back in it, and tells later that it did. What the entry there showed before may
 * not be the place to go to, because another part took its place since.
 */
export function useSetupWays(
  filters: FilterState,
  show: (place: SetupPlace) => void,
) {
  // Where to be once the browser has gone back.
  const awaitedRef = useRef<SetupPlace | null>(null);

  const goBackTo = (place: SetupPlace, steps: number) => {
    if (awaitedRef.current) {
      return;
    }
    if (steps > 0) {
      awaitedRef.current = place;
      window.history.go(-steps);
    } else {
      replaceAddress(setupPath(filters, place));
      show(place);
    }
  };
  const ways: SetupWays = {
    deeper: (place) => {
      if (!awaitedRef.current) {
        pushSetupLevel(setupPath(filters, place));
        show(place);
      }
    },
    up: (place) => goBackTo(place, Math.min(1, setupDepth())),
    instead: (place) => goBackTo(place, setupDepth()),
  };

  return {
    ways,
    isGoingBack: () => awaitedRef.current !== null,
    /** The browser went to another entry, so that one gets the awaited place. */
    arrived: () => {
      const awaited = awaitedRef.current;
      awaitedRef.current = null;
      if (awaited && currentLocation().setup) {
        replaceAddress(setupPath(filters, awaited));
      }
    },
  };
}
